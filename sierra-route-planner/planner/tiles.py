"""Offline map tiles (standard z/x/y web tiles) for the HTML map.

  topo/   USGS US Topo 1:24,000 maps, collars trimmed, stitched seamlessly
  slope/  slope-angle shading from the 3DEP elevation grid (transparent PNG)

Tiles are plain files, so the map works with no internet connection.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

ORIGIN = 20037508.342789244


def lonlat_to_tile(lon, lat, z):
    n = 2 ** z
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return x, y


def tile_bounds_3857(x, y, z):
    size = 2 * ORIGIN / 2 ** z
    x0 = -ORIGIN + x * size
    y1 = ORIGIN - y * size
    return x0, y1 - size, x0 + size, y1


def tile_range(bbox, z):
    w, s, e, n = bbox
    x0, y0 = lonlat_to_tile(w, n, z)
    x1, y1 = lonlat_to_tile(e, s, z)
    return range(x0, x1 + 1), range(y0, y1 + 1)


# slope classes (degrees): CalTopo-like ramp tuned for cross-country travel
SLOPE_RAMP = [  # (min_deg, (r, g, b, a))
    (25, (255, 230, 0, 120)),
    (30, (255, 150, 0, 140)),
    (35, (230, 30, 30, 150)),
    (40, (160, 30, 200, 160)),
    (45, (20, 20, 20, 170)),
]


def _colorize_slope(sl):
    out = np.zeros(sl.shape + (4,), np.uint8)
    for lo, rgba in SLOPE_RAMP:
        out[sl >= lo] = rgba
    out[~np.isfinite(sl)] = 0
    return out


def build_tiles(area_dir: Path, bbox, topo_files, grid, zmin=12, zmax=15, log=print):
    import rasterio
    from rasterio.features import rasterize
    from rasterio.transform import from_bounds
    from rasterio.warp import Resampling, reproject, transform_geom
    from PIL import Image
    from shapely.geometry import box, mapping

    tdir = area_dir / "tiles"
    srcs = [(q, rasterio.open(p)) for q, p in topo_files]
    neat = [(q, transform_geom("EPSG:4269", "EPSG:3857", mapping(box(q["w"], q["s"], q["e"], q["n"]))), ds)
            for q, ds in srcs]
    n_topo = n_slope = 0
    for z in range(zmin, zmax + 1):
        xs, ys = tile_range(bbox, z)
        rs = Resampling.bilinear if z >= 15 else Resampling.average
        for x in xs:
            for y in ys:
                b = tile_bounds_3857(x, y, z)
                tr = from_bounds(*b, 256, 256)
                tb = box(*b)
                # ---- US Topo
                rgb = np.zeros((3, 256, 256), np.uint8)
                filled = np.zeros((256, 256), bool)
                for q, geom, ds in neat:
                    from shapely.geometry import shape
                    if not shape(geom).intersects(tb):
                        continue
                    part = np.zeros((3, 256, 256), np.uint8)
                    for band in range(3):
                        reproject(rasterio.band(ds, band + 1), part[band], dst_transform=tr,
                                  dst_crs="EPSG:3857", resampling=rs)
                    m = rasterize([(geom, 1)], out_shape=(256, 256), transform=tr, fill=0, dtype="uint8") > 0
                    m &= ~filled
                    rgb[:, m] = part[:, m]
                    filled |= m
                if filled.any():
                    rgb[:, ~filled] = 255
                    p = tdir / "topo" / str(z) / str(x)
                    p.mkdir(parents=True, exist_ok=True)
                    Image.fromarray(np.moveaxis(rgb, 0, 2)).save(p / f"{y}.jpg", quality=82)
                    n_topo += 1
                # ---- slope shading
                sl = np.full((256, 256), np.nan, np.float32)
                reproject(grid.layers["slope"], sl, src_transform=grid.transform, src_crs=grid.crs,
                          dst_transform=tr, dst_crs="EPSG:3857", resampling=Resampling.bilinear,
                          src_nodata=None, dst_nodata=np.nan)
                if np.isfinite(sl).any():
                    rgba = _colorize_slope(sl)
                    if rgba[..., 3].any():
                        p = tdir / "slope" / str(z) / str(x)
                        p.mkdir(parents=True, exist_ok=True)
                        Image.fromarray(rgba, "RGBA").save(p / f"{y}.png", optimize=True)
                        n_slope += 1
        log(f"  zoom {z}: done")
    for _, ds in srcs:
        ds.close()
    log(f"  {n_topo} topo tiles and {n_slope} slope tiles in {tdir}")
    return tdir
