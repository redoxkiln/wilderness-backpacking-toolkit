"""Download and cache free USGS data for an area.

Every source is public-domain USGS data served from The National Map's
staged-products bucket (prd-tnm.s3.amazonaws.com). No accounts, no API keys.

  * 3DEP 1/3 arc-second (about 10 m) elevation, read straight out of the
    cloud-optimized GeoTIFF so only the needed window is downloaded
  * US Topo 1:24,000 maps as GeoTIFFs, one per 7.5-minute quad
  * TopoMapVector packages, one per quad: lakes and streams (NHD), trails,
    woodland cover and contours
  * GNIS place names for the state
"""
from __future__ import annotations

import csv
import io
import math
import os
import re
import shutil
import urllib.request
import zipfile
from pathlib import Path

BUCKET = "https://prd-tnm.s3.amazonaws.com"
STATE_NAMES = {"CA": "California", "NV": "Nevada", "OR": "Oregon", "WA": "Washington",
               "ID": "Idaho", "MT": "Montana", "WY": "Wyoming", "UT": "Utah",
               "CO": "Colorado", "AZ": "Arizona", "NM": "New_Mexico"}
PKG_DIR = Path(__file__).resolve().parent.parent


def log(msg):
    print(msg, flush=True)


# ----------------------------------------------------------------- helpers
def http_get(url: str, dest: Path | None = None, timeout: int = 300) -> bytes | None:
    req = urllib.request.Request(url, headers={"User-Agent": "sierra-route-planner/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if dest is None:
            return r.read()
        tmp = dest.with_suffix(dest.suffix + ".part")
        with open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, length=1 << 20)
        tmp.replace(dest)
    return None


def s3_list(prefix: str) -> list[tuple[str, int]]:
    """List keys (and sizes) under a prefix in the USGS bucket."""
    out, token = [], None
    while True:
        url = f"{BUCKET}/?list-type=2&prefix={urllib.request.quote(prefix)}"
        if token:
            url += f"&continuation-token={urllib.request.quote(token)}"
        xml = http_get(url).decode()
        out += [(k, int(s)) for k, s in re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>", xml, re.S)]
        m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", xml)
        if not m:
            return out
        token = m.group(1)


# ------------------------------------------------------------------- quads
def build_quad_index(state="CA"):
    """Download the USGS map index for a state (about 2 MB) and write
    data/<state>_quads.csv: every 7.5-minute quad name and its bounds."""
    import pyogrio
    path = PKG_DIR / "data" / f"{state.lower()}_quads.csv"
    sname = STATE_NAMES[state.upper()]
    tmp = PKG_DIR / "data" / f"_mapindex_{state.lower()}"
    tmp.mkdir(parents=True, exist_ok=True)
    zpath = tmp / "index.zip"
    log(f"  downloading the USGS quad index for {sname.replace('_', ' ')}")
    http_get(f"{BUCKET}/StagedProducts/MapIndices/GDB/MAPINDICES_{sname}_State_GDB.zip", zpath)
    with zipfile.ZipFile(zpath) as z:
        z.extractall(tmp)
    gdb = next(tmp.rglob("*.gdb"))
    df = pyogrio.read_dataframe(gdb, layer="CellGrid_7_5Minute").to_crs(4269)
    rows = sorted((r["cell_name"], r["primary_state"], *[round(v, 5) for v in r.geometry.bounds])
                  for _, r in df.iterrows())
    with open(path, "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["name", "state", "west", "south", "east", "north"])
        wr.writerows(rows)
    shutil.rmtree(tmp, ignore_errors=True)
    log(f"  wrote {len(rows)} quads to {path.name}")
    return path


def load_quad_index(state="CA"):
    path = PKG_DIR / "data" / f"{state.lower()}_quads.csv"
    if not path.exists():
        build_quad_index(state)
    with open(path, encoding="utf-8") as f:
        return [dict(name=r["name"], w=float(r["west"]), s=float(r["south"]),
                     e=float(r["east"]), n=float(r["north"])) for r in csv.DictReader(f)]


def quads_for_bbox(bbox, state="CA"):
    w, s, e, n = bbox
    return [q for q in load_quad_index(state)
            if q["w"] < e and q["e"] > w and q["s"] < n and q["n"] > s]


def _quad_file_name(name):
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")


# ----------------------------------------------------------------- leaflet
def ensure_leaflet():
    """Leaflet (the map library, BSD-2-Clause) lives in vendor/leaflet so maps work
    offline. Fetch it once from the npm registry if it is missing."""
    import tarfile
    dest = PKG_DIR / "vendor" / "leaflet"
    if (dest / "leaflet.js").exists():
        return dest
    log("  downloading Leaflet 1.9.4 (map library, one time)")
    data = http_get("https://registry.npmjs.org/leaflet/-/leaflet-1.9.4.tgz")
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
        for m in t.getmembers():
            if not m.isfile():
                continue
            name = m.name.replace("\\", "/")
            if name == "package/LICENSE":
                rel = "LICENSE"
            elif name in ("package/dist/leaflet.js", "package/dist/leaflet.css") or \
                    (name.startswith("package/dist/images/") and name.endswith(".png")):
                rel = name[len("package/dist/"):]
            else:
                continue
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(t.extractfile(m).read())
    return dest


# -------------------------------------------------------------- elevation
def dem_tile_names(bbox):
    """1x1 degree 3DEP tiles covering a bbox, e.g. n39w120."""
    w, s, e, n = bbox
    names = []
    for lat in range(math.floor(s), math.floor(n - 1e-9) + 1):
        for lon in range(math.floor(w), math.floor(e - 1e-9) + 1):
            names.append(f"n{lat + 1:02d}w{-lon:03d}")
    return names


def fetch_dem(bbox, dest: Path, margin_deg=0.01):
    """Read just the bbox window out of the 1/3 arc-second 3DEP tiles."""
    import rasterio
    from rasterio.merge import merge

    if dest.exists():
        return dest
    w, s, e, n = bbox
    b = (w - margin_deg, s - margin_deg, e + margin_deg, n + margin_deg)
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
               GDAL_HTTP_MULTIRANGE="YES", GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES")
    if not (os.environ.get("CURL_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE")):
        try:  # GDAL's own downloader needs a certificate list on some Windows installs
            import certifi
            env["CURL_CA_BUNDLE"] = certifi.where()
        except ImportError:
            pass
    with rasterio.Env(**env):
        srcs = []
        for t in dem_tile_names(b):
            url = f"/vsicurl/{BUCKET}/StagedProducts/Elevation/13/TIFF/current/{t}/USGS_13_{t}.tif"
            log(f"  elevation tile {t} (reading only the window you need)")
            srcs.append(rasterio.open(url))
        arr, transform = merge(srcs, bounds=b)
        profile = srcs[0].profile
        for sds in srcs:
            sds.close()
    profile.update(driver="GTiff", height=arr.shape[1], width=arr.shape[2], transform=transform,
                   compress="deflate", tiled=True, blockxsize=256, blockysize=256, count=1)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(dest, "w", **profile) as out:
        out.write(arr[0], 1)
    return dest


# ---------------------------------------------------------------- US Topo
def fetch_ustopo(quad_name, state, dest_dir: Path):
    """Newest US Topo GeoTIFF for a quad (about 6 MB each)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    fname = _quad_file_name(quad_name)
    existing = sorted(dest_dir.glob(f"{state}_{fname}_*_TM_geo.tif"))
    if existing:
        return existing[-1]
    keys = [k for k, _ in s3_list(f"StagedProducts/Maps/USTopo/GeoTIFF/{state}/{state}_{fname}_")
            if re.fullmatch(rf".*/{state}_{fname}_\d{{8}}_TM_geo\.tif", k)]
    if not keys:
        log(f"  no US Topo GeoTIFF found for {quad_name}")
        return None
    key = sorted(keys)[-1]
    dest = dest_dir / key.rsplit("/", 1)[1]
    log(f"  US Topo map: {quad_name}")
    http_get(f"{BUCKET}/{key}", dest)
    return dest


# ---------------------------------------------------------- vector layers
def fetch_vector(quad_name, state, dest_dir: Path):
    """TopoMapVector GeoPackage for a quad: hydrography, trails, woodland."""
    fname = _quad_file_name(quad_name)
    qdir = dest_dir / fname
    found = list(qdir.glob("*.gpkg"))
    if found:
        return found[0]
    key = f"StagedProducts/TopoMapVector/{state}/GPKG/VECTOR_{fname}_{state}_7_5_Min_GPKG.zip"
    log(f"  lakes, streams and trails: {quad_name}")
    try:
        data = http_get(f"{BUCKET}/{key}")
    except Exception as exc:  # noqa: BLE001
        log(f"  could not get vector data for {quad_name}: {exc}")
        return None
    qdir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for m in z.namelist():
            if m.lower().endswith(".gpkg"):
                target = qdir / Path(m).name
                with z.open(m) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
    found = list(qdir.glob("*.gpkg"))
    return found[0] if found else None


# ------------------------------------------------------------ place names
GNIS_KEEP = {"Lake", "Summit", "Gap", "Ridge", "Stream", "Valley", "Basin", "Flat",
             "Spring", "Falls", "Pillar", "Cliff", "Range", "Reservoir", "Glacier",
             "Bench", "Slope", "Locale", "Trail", "Crater", "Swamp", "Rapids", "Area"}


def fetch_names(bbox, state, dest: Path, margin_deg=0.03):
    if dest.exists():
        return dest
    log("  place names (GNIS)")
    data = http_get(f"{BUCKET}/StagedProducts/GeographicNames/DomesticNames/DomesticNames_{state}_Text.zip")
    w, s, e, n = bbox
    rows = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        member = [m for m in z.namelist() if m.endswith(".txt")][0]
        with z.open(member) as f:
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"), delimiter="|")
            for r in reader:
                try:
                    lat, lon = float(r["prim_lat_dec"]), float(r["prim_long_dec"])
                except ValueError:
                    continue
                if (w - margin_deg) <= lon <= (e + margin_deg) and (s - margin_deg) <= lat <= (n + margin_deg):
                    if r["feature_class"] in GNIS_KEEP:
                        rows.append((r["feature_name"], r["feature_class"], lat, lon, r["map_name"]))
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["name", "feature_class", "lat", "lon", "quad"])
        wr.writerows(rows)
    log(f"  kept {len(rows)} names")
    return dest


# ---------------------------------------------------------------- driver
def fetch_area(area: dict, area_dir: Path):
    bbox, state = area["bbox"], area.get("state", "CA")
    raw = area_dir / "raw"
    quads = quads_for_bbox(bbox, state)
    log(f"Area '{area['name']}': {len(quads)} USGS 7.5-minute quads: " + ", ".join(q["name"] for q in quads))
    fetch_dem(bbox, raw / "dem_3dep_13.tif")
    topo, vec = [], []
    for q in quads:
        t = fetch_ustopo(q["name"], state, raw / "ustopo")
        v = fetch_vector(q["name"], state, raw / "vector")
        if t:
            topo.append((q, t))
        if v:
            vec.append((q, v))
    fetch_names(bbox, state, area_dir / "names.csv")
    return quads, topo, vec
