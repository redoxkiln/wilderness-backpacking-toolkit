"""Turn raw downloads into one analysis grid in UTM meters.

Produces, on a regular grid (default 15 m):
  z           elevation (m)
  slope       hillside steepness (degrees)
  broken      slope variability, a rough proxy for broken ground/talus
  lake        lakes and reservoirs (impassable)
  marsh, ice  swamp/marsh and glacier/permanent snow
  trail       USGS trail lines
  wood        USGS woodland cover
  water_dist  distance (m) to perennial water (lake or perennial stream)
  water_id    which water feature is nearest (index into water_names)
  seasonal_dist  distance (m) to intermittent streams/lakes
"""
from __future__ import annotations

import json
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore", message=".*Measured.*")
warnings.filterwarnings("ignore", message=".*CLIPPOLY.*")


def utm_epsg(lon, lat):
    zone = int((lon + 180) // 6) + 1
    return (26900 + zone) if lat >= 0 else (32700 + zone)  # NAD83 UTM north zones


@dataclass
class Grid:
    z: np.ndarray
    transform: object
    crs: str
    res: float
    layers: dict = field(default_factory=dict)
    water_names: list = field(default_factory=list)

    @property
    def shape(self):
        return self.z.shape

    def rc_to_xy(self, r, c):
        x = self.transform.c + (np.asarray(c) + 0.5) * self.res
        y = self.transform.f - (np.asarray(r) + 0.5) * self.res
        return x, y

    def xy_to_rc(self, x, y):
        c = np.floor((np.asarray(x) - self.transform.c) / self.res).astype(int)
        r = np.floor((self.transform.f - np.asarray(y)) / self.res).astype(int)
        return r, c

    def lonlat_to_rc(self, lon, lat):
        from pyproj import Transformer
        t = Transformer.from_crs(4326, self.crs, always_xy=True)
        x, y = t.transform(lon, lat)
        return self.xy_to_rc(x, y)

    def rc_to_lonlat(self, r, c):
        from pyproj import Transformer
        t = Transformer.from_crs(self.crs, 4326, always_xy=True)
        x, y = self.rc_to_xy(r, c)
        return t.transform(x, y)

    # -------------------------------------------------------- persistence
    def save(self, path: Path):
        np.savez_compressed(path, z=self.z, res=self.res, crs=self.crs,
                            transform=np.array(self.transform)[:6],
                            water_names=json.dumps(self.water_names),
                            **{f"L_{k}": v for k, v in self.layers.items()})

    @classmethod
    def load(cls, path: Path):
        from affine import Affine
        d = np.load(path, allow_pickle=False)
        layers = {k[2:]: d[k] for k in d.files if k.startswith("L_")}
        return cls(z=d["z"], transform=Affine(*d["transform"]), crs=str(d["crs"]),
                   res=float(d["res"]), layers=layers, water_names=json.loads(str(d["water_names"])))


# ------------------------------------------------------------- building
def build_grid(dem_path: Path, bbox, res: float) -> Grid:
    import rasterio
    from rasterio.warp import reproject, Resampling, transform_bounds
    from affine import Affine

    w, s, e, n = bbox
    epsg = utm_epsg((w + e) / 2, (s + n) / 2)
    crs = f"EPSG:{epsg}"
    x0, y0, x1, y1 = transform_bounds("EPSG:4326", crs, w, s, e, n, densify_pts=21)
    x0, y1 = np.floor(x0 / res) * res, np.ceil(y1 / res) * res
    cols = int(np.ceil((x1 - x0) / res))
    rows = int(np.ceil((y1 - y0) / res))
    transform = Affine(res, 0, x0, 0, -res, y1)
    z = np.full((rows, cols), np.nan, dtype=np.float32)
    with rasterio.open(dem_path) as src:
        reproject(rasterio.band(src, 1), z, dst_transform=transform, dst_crs=crs,
                  resampling=Resampling.bilinear, dst_nodata=np.nan)
    if np.isnan(z).any():
        # fill tiny gaps with nearest valid value
        from scipy import ndimage
        mask = np.isnan(z)
        idx = ndimage.distance_transform_edt(mask, return_distances=False, return_indices=True)
        z = z[tuple(idx)]
    return Grid(z=z, transform=transform, crs=crs, res=res)


def add_terrain(grid: Grid):
    from scipy import ndimage
    z = grid.z.astype(np.float64)
    gy, gx = np.gradient(z, grid.res)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    m1 = ndimage.uniform_filter(slope, 5)
    m2 = ndimage.uniform_filter(slope * slope, 5)
    broken = np.sqrt(np.clip(m2 - m1 * m1, 0, None))
    grid.layers["slope"] = slope.astype(np.float32)
    grid.layers["broken"] = broken.astype(np.float32)


def _read_layer(gpkg, layer, crs, bbox_ll):
    import pyogrio
    try:
        df = pyogrio.read_dataframe(gpkg, layer=layer)
    except Exception:  # noqa: BLE001
        return None
    if df is None or len(df) == 0:
        return None
    df = df[df.geometry.notna()]
    df = df.to_crs(crs)
    return df


def _rasterize(geoms, grid, all_touched=False, values=None, dtype="uint8"):
    from rasterio.features import rasterize
    if values is None:
        shapes = [(g, 1) for g in geoms if g is not None and not g.is_empty]
    else:
        shapes = [(g, int(v)) for g, v in zip(geoms, values) if g is not None and not g.is_empty]
    if not shapes:
        return np.zeros(grid.shape, dtype=dtype)
    return rasterize(shapes, out_shape=grid.shape, transform=grid.transform,
                     all_touched=all_touched, fill=0, dtype=dtype)


PERENNIAL_LAKE = {39004, 39009, 39010, 39011, 39012, 43600, 43601, 43603, 43604, 43605, 43606,
                  43607, 43608, 43609, 43610, 43611, 43612, 43613, 43614, 43615, 43617, 43618,
                  43619, 43621, 43623, 43624, 43625, 43626}


def add_vectors(grid: Grid, vector_files, bbox_ll):
    """Rasterize hydrography, trails and woodland from TopoMapVector packages."""
    import pandas as pd
    from scipy import ndimage

    parts = {k: [] for k in ("wb", "fl", "trail", "wood")}
    for _, gpkg in vector_files:
        for key, layer in (("wb", "NHDWaterbody"), ("fl", "NHDFlowline"),
                           ("trail", "Trans_TrailSegment"), ("wood", "LANDCOVER_WOODLAND")):
            df = _read_layer(gpkg, layer, grid.crs, bbox_ll)
            if df is not None:
                parts[key].append(df)
    cat = {k: (pd.concat(v, ignore_index=True) if v else None) for k, v in parts.items()}

    shape = grid.shape
    lake = np.zeros(shape, np.uint8)
    marsh = np.zeros(shape, np.uint8)
    ice = np.zeros(shape, np.uint8)
    seasonal_lake = np.zeros(shape, np.uint8)
    water_names = ["unnamed water"]
    water_id = np.zeros(shape, np.int32)

    wb = cat["wb"]
    if wb is not None:
        wb["FType"] = wb["FType"].astype(int)
        wb["FCode"] = wb["FCode"].astype(int)
        lakes = wb[wb["FType"].isin([390, 436])]
        perennial = lakes[lakes["FCode"].isin(PERENNIAL_LAKE) | (lakes["FType"] == 436)]
        intermittent = lakes[~lakes.index.isin(perennial.index)]
        lake = _rasterize(perennial.geometry, grid)
        seasonal_lake = _rasterize(intermittent.geometry, grid)
        marsh = _rasterize(wb[wb["FType"] == 466].geometry, grid)
        ice = _rasterize(wb[wb["FType"] == 378].geometry, grid)
        # label lakes so the nearest-water lookup can name them
        ids = []
        for name in perennial["GNIS_Name"].fillna(""):
            if name:
                water_names.append(name)
                ids.append(len(water_names) - 1)
            else:
                ids.append(0)
        if len(perennial):
            water_id = np.maximum(water_id, _rasterize(perennial.geometry, grid, values=ids, dtype="int32"))

    perennial_stream = np.zeros(shape, np.uint8)
    seasonal_stream = np.zeros(shape, np.uint8)
    fl = cat["fl"]
    if fl is not None:
        fl["FCode"] = fl["FCode"].astype(int)
        per = fl[fl["FCode"] == 46006]
        sea = fl[fl["FCode"].isin([46003, 46007, 46000])]
        perennial_stream = _rasterize(per.geometry, grid, all_touched=True)
        seasonal_stream = _rasterize(sea.geometry, grid, all_touched=True)
        ids = []
        for name in per["GNIS_Name"].fillna(""):
            if name:
                if name not in water_names:
                    water_names.append(name)
                ids.append(water_names.index(name))
            else:
                ids.append(0)
        if len(per):
            sid = _rasterize(per.geometry, grid, all_touched=True, values=ids, dtype="int32")
            water_id = np.where(water_id > 0, water_id, sid)

    trail = np.zeros(shape, np.uint8)
    if cat["trail"] is not None:
        trail = _rasterize(cat["trail"].geometry, grid, all_touched=True)
    wood = np.zeros(shape, np.uint8)
    if cat["wood"] is not None:
        wood = _rasterize(cat["wood"].geometry, grid)

    water = (lake > 0) | (perennial_stream > 0)
    dist, idx = ndimage.distance_transform_edt(~water, sampling=grid.res, return_indices=True)
    near_id = water_id[idx[0], idx[1]]
    sdist = ndimage.distance_transform_edt(~((seasonal_stream > 0) | (seasonal_lake > 0)), sampling=grid.res)

    grid.layers.update(lake=lake, marsh=marsh, ice=ice, trail=trail, wood=wood,
                       perennial_stream=perennial_stream, seasonal_stream=seasonal_stream,
                       water_dist=dist.astype(np.float32), water_id=near_id.astype(np.int32),
                       seasonal_dist=sdist.astype(np.float32))
    grid.water_names = water_names
    # keep the vectors for the map
    return cat


def save_map_vectors(cat, out_path: Path):
    """Write trails and water as GeoJSON (lon/lat) for the HTML map."""
    feats = []
    if cat.get("trail") is not None:
        t = cat["trail"].to_crs(4326)
        for g, nm in zip(t.geometry, t.get("name", [None] * len(t))):
            if g is not None and not g.is_empty:
                feats.append({"type": "Feature", "properties": {"kind": "trail", "name": nm or ""},
                              "geometry": g.simplify(0.00005).__geo_interface__})
    out_path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
