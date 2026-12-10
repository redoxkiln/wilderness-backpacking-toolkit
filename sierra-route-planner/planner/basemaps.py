"""Base maps for the HTML trip map: offline topo plus free online topo and imagery.

Each source says, in plain words, why you would pick it, and carries the credit its owner asks
for. The list is plain data (`basemap_list()`), so a later 3D view can reuse the same sources.

Endpoints and terms were checked on December 10, 2026:

  USGS Imagery Only   basemap.nationalmap.gov (cached tiles to zoom 16, refreshed June 2024).
                      Public domain. The old "USGS Imagery Topo" service has been retired.
  NAIP Plus           imagery.nationalmap.gov USGSNAIPPlus ImageServer (exportImage, no tile cache).
                      USDA NAIP and state orthoimagery, public domain.
  Sentinel-2 cloudless EOX tiles.maps.eox.at, layer s2cloudless-2025_3857.
                      CC BY-NC-SA 4.0: personal, non-commercial use, credit required.
  Sentinel-2 / Landsat by date
                      NASA GIBS WMTS, layers HLS_S30_ / HLS_L30_Nadir_BRDF_Adjusted_Reflectance
                      (30 m, one image per pass). Dates come from NASA CMR. NASA open data.
  Esri World Imagery  ibasemaps-api.arcgis.com with an ArcGIS Location Platform API key
                      (free tier: 2 million tiles a month). Esri's terms require an account and
                      credit, and bar saving tiles for offline use, so this layer only appears
                      when a key is set (see `arcgis_key()`).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

PLANNER_DIR = Path(__file__).resolve().parent.parent
KEY_FILE = PLANNER_DIR / "arcgis_key.txt"

GIBS = ("https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/{layer}/default/{time}/"
        "GoogleMapsCompatible_Level12/{z}/{y}/{x}.png")


def arcgis_key() -> str:
    """ArcGIS API key from the ARCGIS_API_KEY environment variable or arcgis_key.txt (git-ignored)."""
    k = os.environ.get("ARCGIS_API_KEY", "").strip()
    if not k and KEY_FILE.exists():
        k = KEY_FILE.read_text(encoding="utf-8").strip()
    return k


def basemap_list(tiles_rel: str, minz: int = 12, maxz: int = 15, esri_key: str | None = None):
    """The base maps, in the order shown. tiles_rel: path from map.html to the area's tiles folder."""
    key = arcgis_key() if esri_key is None else esri_key
    L = [
        dict(id="topo", group="Topo maps", name="US Topo (offline)", online=False, kind="xyz",
             url=f"{tiles_rel}/topo/{{z}}/{{x}}/{{y}}.jpg", minZoom=minz, maxNativeZoom=maxz, maxZoom=17,
             attribution="USGS US Topo",
             why="Works with no signal. The same 1:24,000 USGS maps as your Garmin topo.",
             detail="Built with the area, so it covers only the area box and zoom levels "
                    f"{minz} to {maxz}. Contours, named lakes, passes and trails as USGS mapped them."),
        dict(id="usgs-topo", group="Topo maps", name="USGS Topo (online)", online=True, kind="xyz",
             url="https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/tile/{z}/{y}/{x}",
             maxNativeZoom=16, maxZoom=18,
             attribution="USGS The National Map",
             why="Topo outside the built area, with shaded relief.",
             detail="Needs internet. The National Map's seamless topo base, public domain."),
        dict(id="usgs-imagery", group="Aerial and satellite photos", name="USGS imagery", online=True,
             kind="xyz",
             url="https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}",
             maxNativeZoom=16, maxZoom=18,
             attribution="USDA, USGS The National Map: Orthoimagery",
             why="Closest to the Google Earth look. Fast, seamless summer photos for a first look at "
                 "terrain, meadows and forest.",
             detail="Needs internet. Aerial photos (mostly USDA NAIP) cached as tiles, so it loads quickly, but "
                    "the sharpest zoom is 16 (about 2 m per pixel) and the cache was last refreshed in June 2024. "
                    "Public domain."),
        dict(id="naip", group="Aerial and satellite photos", name="NAIP aerial photos (sharpest)", online=True,
             kind="arcgis-export",
             url="https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer/exportImage",
             maxNativeZoom=18, maxZoom=19,
             attribution="USDA NAIP and state orthoimagery via USGS The National Map",
             why="The most detail of any free source: about 60 cm per pixel. Zoom in on talus, slabs, "
                 "chutes, brush and campsites before you commit to a cross-country line.",
             detail="Needs internet. The newest USDA aerial photos, drawn on demand, so tiles appear a little "
                    "slower than the others. California is flown every two to three years in early summer, "
                    "so snow and water levels show one day of one year. Public domain."),
        dict(id="esri", group="Aerial and satellite photos", name="Esri World Imagery", online=True, kind="xyz",
             url="https://ibasemaps-api.arcgis.com/arcgis/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
                 + (f"?token={key}" if key else ""),
             maxNativeZoom=18, maxZoom=19, needs_key=not key,
             attribution="Powered by Esri | Esri, Vantor, Earthstar Geographics, and the GIS User Community",
             why="A second high-resolution photo to compare with NAIP, often from a different year or season, "
                 "which helps when one has shadows or snow over the spot you care about.",
             detail="Needs internet and a free ArcGIS Location Platform API key (2 million tiles a month free). "
                    "Esri's terms require the key and the credit, and don't allow saving these tiles for offline "
                    "use. Put the key in arcgis_key.txt in the planner folder and rebuild the map."
                    if not key else
                    "Needs internet. Uses your ArcGIS API key from arcgis_key.txt (free tier 2 million tiles a "
                    "month). Esri's terms require the credit and don't allow saving these tiles for offline use. "
                    "The key is written into map.html, so don't post this map publicly."),
        dict(id="s2-cloudless", group="Aerial and satellite photos", name="Sentinel-2 cloudless 2025", online=True,
             kind="xyz",
             url="https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2025_3857/default/GoogleMapsCompatible/{z}/{y}/{x}.jpg",
             maxNativeZoom=15, maxZoom=17,
             attribution='<a href="https://s2maps.eu" target="_blank" rel="noopener">Sentinel-2 cloudless</a> by EOX IT '
                         'Services GmbH (contains modified Copernicus Sentinel data 2025), '
                         '<a href="https://creativecommons.org/licenses/by-nc-sa/4.0/" target="_blank" rel="noopener">CC BY-NC-SA 4.0</a>',
             why="One clean, cloud-free satellite picture of the whole range from 2025. Good for the big picture: "
                 "which basins are rock, forest or meadow, and how routes link up.",
             detail="Needs internet. Built from many 2025 Sentinel-2 passes with clouds removed, at 10 m per "
                    "pixel, so it blurs past zoom 15. Free for personal, non-commercial use with the credit shown."),
        dict(id="s2-date", group="Satellite by date (snow and conditions)", name="Sentinel-2 on a date",
             online=True, kind="gibs-date", layer="HLS_S30_Nadir_BRDF_Adjusted_Reflectance", collection="HLSS30",
             url=GIBS.replace("{layer}", "HLS_S30_Nadir_BRDF_Adjusted_Reflectance"),
             maxNativeZoom=12, maxZoom=16,
             attribution="NASA GIBS, Harmonized Landsat Sentinel-2 (contains modified Copernicus Sentinel data)",
             why="Recent snow cover. A new picture every 2 to 5 days, so you can see whether a pass or north "
                 "slope still holds snow a few weeks before a trip.",
             detail="Needs internet. NASA's 30 m version of Sentinel-2, about 2 to 4 days behind. Each date is "
                    "one satellite pass: parts of the map can be blank (no pass that day) or white with cloud. "
                    "Use Find clear dates to list recent passes with little cloud. NASA open data."),
        dict(id="landsat-date", group="Satellite by date (snow and conditions)", name="Landsat on a date",
             online=True, kind="gibs-date", layer="HLS_L30_Nadir_BRDF_Adjusted_Reflectance", collection="HLSL30",
             url=GIBS.replace("{layer}", "HLS_L30_Nadir_BRDF_Adjusted_Reflectance"),
             maxNativeZoom=12, maxZoom=16,
             attribution="NASA GIBS, Harmonized Landsat Sentinel-2 (USGS/NASA Landsat 8 and 9)",
             why="More dates for snow checks when Sentinel-2 was cloudy, and history back to 2013 to compare "
                 "this year with a past trip.",
             detail="Needs internet. Landsat 8 and 9 at 30 m, a pass about every 8 days, same look as the "
                    "Sentinel-2 layer so dates can be compared. NASA and USGS open data."),
    ]
    return L


def basemaps_js() -> str:
    """The browser code for the base-map picker (inlined into map.html)."""
    return (Path(__file__).with_name("basemaps.js")).read_text(encoding="utf-8")


def basemaps_json(tiles_rel: str, minz: int = 12, maxz: int = 15) -> str:
    return json.dumps(basemap_list(tiles_rel, minz, maxz))
