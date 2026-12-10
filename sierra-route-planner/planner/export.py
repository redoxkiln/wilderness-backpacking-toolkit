"""Write the trip out: GPX for the Garmin, GeoJSON, and an offline HTML report."""
from __future__ import annotations

import html
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np

from . import basemaps
from .names import trip_report_searches
from .settings import FT_PER_M, M_PER_MI

DAY_COLORS = ["#d62728", "#1f77b4", "#2ca02c", "#9467bd", "#ff7f0e", "#17becf", "#8c564b", "#e377c2",
              "#bcbd22", "#7f7f7f"]


def _simplify_idx(x, y, tol):
    """Douglas-Peucker on index arrays; returns kept indices."""
    keep = np.zeros(len(x), bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(x) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        dx, dy = x[b] - x[a], y[b] - y[a]
        seg = np.hypot(dx, dy) or 1e-9
        d = np.abs(dy * (x[a + 1:b] - x[a]) - dx * (y[a + 1:b] - y[a])) / seg
        k = int(np.argmax(d))
        if d[k] > tol:
            m = a + 1 + k
            keep[m] = True
            stack += [(a, m), (m, b)]
    return np.nonzero(keep)[0]


def day_tracks(grid, P, days, tol_m=6.0):
    x, y = grid.rc_to_xy(P.rows, P.cols)
    out = []
    for d in days:
        i0, i1 = d["start_i"], d["end_i"]
        idx = _simplify_idx(x[i0:i1 + 1], y[i0:i1 + 1], tol_m) + i0
        out.append(idx)
    return out


# ------------------------------------------------------------------- GPX
# Garmin's own track colors (GpxExtensions v3), in day order, as close as possible to DAY_COLORS.
GARMIN_DAY_COLORS = ["Red", "Blue", "DarkGreen", "Magenta", "DarkYellow", "Cyan", "DarkRed", "DarkBlue",
                     "DarkMagenta", "DarkGray"]
GPX_HEAD = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<gpx version="1.1" creator="sierra-route-planner" xmlns="http://www.topografix.com/GPX/1/1" '
            'xmlns:gpxx="http://www.garmin.com/xmlschemas/GpxExtensions/v3" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
            'xsi:schemaLocation="http://www.topografix.com/GPX/1/1 http://www.topografix.com/GPX/1/1/gpx.xsd '
            'http://www.garmin.com/xmlschemas/GpxExtensions/v3 '
            'http://www8.garmin.com/xmlschemas/GpxExtensionsv3.xsd">')
MAX_TRACK_POINTS = 1000  # far under the Montana's limits (20,000-point track log, 250 saved tracks)


def gps_prefix(title):
    """Short tag in front of every waypoint name, so waypoints from different trips
    never share a name on the GPS (Garmin devices merge or replace same-name waypoints)."""
    words = [w for w in "".join(c if c.isalnum() else " " for c in title).split() if w]
    tag = "".join(w[0] for w in words[:4]).upper()
    return tag or "TRIP"


def _capped_idx(x, y, tol_m=6.0, max_pts=MAX_TRACK_POINTS):
    idx = _simplify_idx(x, y, tol_m)
    while len(idx) > max_pts:
        tol_m *= 1.5
        idx = _simplify_idx(x, y, tol_m)
    return idx


def _wpt(lat, lon, ele, name, note, sym):
    e = escape(note)
    return (f'<wpt lat="{lat:.6f}" lon="{lon:.6f}">' + (f"<ele>{ele:.1f}</ele>" if ele is not None else "")
            + f"<name>{escape(name)}</name><cmt>{e}</cmt><desc>{e}</desc><sym>{sym}</sym></wpt>")


def _trk(name, note, lat, lon, z, color):
    out = [f"<trk><name>{escape(name)}</name>" + (f"<cmt>{escape(note)}</cmt><desc>{escape(note)}</desc>" if note else "")
           + f"<extensions><gpxx:TrackExtension><gpxx:DisplayColor>{color}</gpxx:DisplayColor>"
           + "</gpxx:TrackExtension></extensions><trkseg>"]
    out += [f'<trkpt lat="{a:.6f}" lon="{b:.6f}"><ele>{c:.1f}</ele></trkpt>' for a, b, c in zip(lat, lon, z)]
    out.append("</trkseg></trk>")
    return out


def write_gpx(path: Path, title, grid, trip, labels=(), prefix=None):
    """route.gpx: one track per day (Garmin colors) plus start, camps, lunch, cruxes and
    water as waypoints. Plain GPX 1.1 that BaseCamp, Garmin Explore and the Montana read."""
    P = trip.profile
    tag = (prefix or gps_prefix(title)).strip()
    x, y = grid.rc_to_xy(P.rows, P.cols)
    W = []
    first, last = labels[0] if labels else "Start", labels[-1] if labels else "Exit"
    W.append((P.lat[0], P.lon[0], P.z[0], f"{tag} Start", f"{title}: start, {first}.", "Trail Head"))
    if (P.lat[0], P.lon[0]) != (P.lat[-1], P.lon[-1]):
        W.append((P.lat[-1], P.lon[-1], P.z[-1], f"{tag} Exit", f"{title}: exit, {last}.", "Trail Head"))
    for d in trip.days:
        if "camp" in d:
            c = d["camp"]
            W.append((c["lat"], c["lon"], c["elev_ft"] / FT_PER_M, f"{tag} D{d['day']} Camp",
                      f"Day {d['day']} camp. {c['label']}. Water {c['water_ft']:.0f} ft ({c['water_name']}).", "Campground"))
        if "lunch" in d:
            l = d["lunch"]
            W.append((l["lat"], l["lon"], None, f"{tag} D{d['day']} Lunch",
                      f"Day {d['day']} lunch and water stop, mile {l['mile']:.1f}. Water {l['water_ft']:.0f} ft ({l['water_name']}).", "Picnic Area"))
    for c in trip.cruxes:
        W.append((c["lat"], c["lon"], c["elev_ft"] / FT_PER_M, f"{tag} Crux mi {c['mile']:.1f}",
                  f"{c['label']}. {c['elev_ft']:,.0f} ft. Max map slope {c['max_slope']:.0f} deg: {c['guess']}. Verify.", "Summit"))
    for w in trip.water:
        W.append((w["lat"], w["lon"], None, f"{tag} H2O mi {w['mile']:.1f}", f"Perennial water: {w['name']}.", "Drinking Water"))
    seen, uniq = set(), []
    for w in W:  # names must be unique on the device
        name, k = w[3], 2
        while name in seen:
            name, k = f"{w[3]} {k}", k + 1
        seen.add(name)
        uniq.append((w[0], w[1], w[2], name, w[4], w[5]))
    out = [GPX_HEAD, f"<metadata><name>{escape(title)}</name><desc>{escape(title)}: one track per day, "
           f"waypoints prefixed {escape(tag)}.</desc><time>{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}</time></metadata>"]
    out += [_wpt(*w) for w in uniq]
    for d in trip.days:
        i0, i1 = d["start_i"], d["end_i"]
        idx = _capped_idx(x[i0:i1 + 1], y[i0:i1 + 1]) + i0
        note = (f"Day {d['day']}: {d['miles']:.1f} mi, +{d['gain_ft']:,.0f} ft / -{d['loss_ft']:,.0f} ft, "
                f"about {d['hours']:.1f} h moving.")
        out += _trk(f"{title} D{d['day']}", note, P.lat[idx], P.lon[idx], P.z[idx],
                    GARMIN_DAY_COLORS[(d["day"] - 1) % len(GARMIN_DAY_COLORS)])
    out.append("</gpx>")
    path.write_text("\n".join(out), encoding="utf-8")


def write_alternatives_gpx(path: Path, title, grid, alt_profiles):
    """alternatives.gpx: the other ways through, kept out of route.gpx so the GPS stays uncluttered."""
    out = [GPX_HEAD, f"<metadata><name>{escape(title)} alternatives</name>"
           f"<time>{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}</time></metadata>"]
    for k, AP in enumerate(alt_profiles, start=1):
        x, y = grid.rc_to_xy(AP.rows, AP.cols)
        idx = _capped_idx(x, y)
        out += _trk(f"{title} Alt {k}", f"Alternative {k}: {AP.dist[-1] / M_PER_MI:.1f} mi.",
                    AP.lat[idx], AP.lon[idx], AP.z[idx], "DarkGray")
    out.append("</gpx>")
    path.write_text("\n".join(out), encoding="utf-8")


# --------------------------------------------------------------- GeoJSON
def trip_geojson(grid, trip, alt_profiles=()):
    P = trip.profile
    feats = []
    for d, idx in zip(trip.days, day_tracks(grid, P, trip.days)):
        feats.append({"type": "Feature", "properties": {"kind": "day", "day": d["day"],
                      "color": DAY_COLORS[(d["day"] - 1) % len(DAY_COLORS)]},
                      "geometry": {"type": "LineString",
                                   "coordinates": [[round(float(P.lon[i]), 6), round(float(P.lat[i]), 6)] for i in idx]}})
    for k, AP in enumerate(alt_profiles, start=1):
        x, y = grid.rc_to_xy(AP.rows, AP.cols)
        idx = _simplify_idx(x, y, 8.0)
        feats.append({"type": "Feature", "properties": {"kind": "alt", "n": k},
                      "geometry": {"type": "LineString",
                                   "coordinates": [[round(float(AP.lon[i]), 6), round(float(AP.lat[i]), 6)] for i in idx]}})
    def pt(lon, lat, **props):
        return {"type": "Feature", "properties": props, "geometry": {"type": "Point", "coordinates": [lon, lat]}}
    for d in trip.days:
        if "camp" in d:
            c = d["camp"]
            feats.append(pt(c["lon"], c["lat"], kind="camp", day=d["day"],
                            text=f"Day {d['day']} camp: {c['label']}<br>{c['elev_ft']:,.0f} ft, water {c['water_ft']:.0f} ft away ({c['water_name']})"))
        if "lunch" in d:
            l = d["lunch"]
            feats.append(pt(l["lon"], l["lat"], kind="lunch", day=d["day"],
                            text=f"Day {d['day']} lunch and water, mile {l['mile']:.1f}<br>{l['water_name']}, {l['water_ft']:.0f} ft from route"))
    for w in trip.water:
        feats.append(pt(w["lon"], w["lat"], kind="water", text=f"Water, mile {w['mile']:.1f}: {w['name']}"))
    for w in trip.seasonal:
        feats.append(pt(w["lon"], w["lat"], kind="seasonal", text=f"Seasonal stream, mile {w['mile']:.1f} (may be dry late season)"))
    for c in trip.cruxes:
        feats.append(pt(c["lon"], c["lat"], kind="crux",
                        text=f"<b>{html.escape(c['label'])}</b><br>mile {c['mile']:.1f}, {c['elev_ft']:,.0f} ft<br>"
                             f"max map slope {c['max_slope']:.0f}&deg;: {c['guess']}"))
    return {"type": "FeatureCollection", "features": feats}


# ------------------------------------------------------------ profile SVG
def profile_svg(trip, alt=None, width=900, height=230):
    P = trip.profile
    mi = P.dist / M_PER_MI
    ft = P.z * FT_PER_M
    pad_l, pad_r, pad_t, pad_b = 48, 10, 12, 28
    lo, hi = np.floor(ft.min() / 500) * 500, np.ceil(ft.max() / 500) * 500
    X = lambda m: pad_l + (width - pad_l - pad_r) * m / max(mi[-1], 1e-6)
    Y = lambda f: pad_t + (height - pad_t - pad_b) * (1 - (f - lo) / max(hi - lo, 1))
    step = max(1, len(mi) // 1500)
    s = [f'<svg viewBox="0 0 {width} {height}" class="profile" role="img" aria-label="Elevation profile">']
    for f in np.arange(lo, hi + 1, 500):
        s.append(f'<line x1="{pad_l}" x2="{width - pad_r}" y1="{Y(f):.1f}" y2="{Y(f):.1f}" class="grid"/>'
                 f'<text x="{pad_l - 4}" y="{Y(f) + 4:.1f}" class="ax" text-anchor="end">{f:,.0f}</text>')
    for m in range(0, int(mi[-1]) + 1, max(1, int(mi[-1] // 10) or 1)):
        s.append(f'<text x="{X(m):.1f}" y="{height - 8}" class="ax" text-anchor="middle">{m} mi</text>')
    for d in trip.days:
        i0, i1 = d["start_i"], d["end_i"]
        pts = " ".join(f"{X(mi[i]):.1f},{Y(ft[i]):.1f}" for i in range(i0, i1 + 1, step))
        col = DAY_COLORS[(d["day"] - 1) % len(DAY_COLORS)]
        s.append(f'<polyline points="{pts} {X(mi[i1]):.1f},{Y(ft[i1]):.1f}" fill="none" stroke="{col}" stroke-width="2"/>')
        if d["day"] > 1:
            s.append(f'<line x1="{X(mi[i0]):.1f}" x2="{X(mi[i0]):.1f}" y1="{pad_t}" y2="{height - pad_b}" class="daysep"/>')
        s.append(f'<text x="{X((mi[i0] + mi[i1]) / 2):.1f}" y="{pad_t + 10}" class="dl" text-anchor="middle">Day {d["day"]}</text>')
    for w in trip.water:
        s.append(f'<circle cx="{X(w["mile"]):.1f}" cy="{height - pad_b - 3}" r="2.5" class="h2o"/>')
    for c in trip.cruxes:
        i = c["i"]
        s.append(f'<path d="M{X(mi[i]):.1f},{Y(ft[i]) - 9:.1f} l-5,-8 h10 z" class="crux"/>')
    s.append("</svg>")
    return "\n".join(s)


# ------------------------------------------------------------------ HTML
CSS = """
*{box-sizing:border-box} body{margin:0;font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#222}
#wrap{display:flex;height:100vh} #map{flex:1 1 60%;min-width:300px} #side{flex:1 1 40%;max-width:720px;overflow:auto;padding:14px 18px;border-left:1px solid #ddd}
@media(max-width:900px){#wrap{flex-direction:column;height:auto} #map{height:60vh} #side{max-width:none;border:0}}
h1{font-size:19px;margin:0 0 4px} h2{font-size:15px;margin:18px 0 6px;border-bottom:1px solid #eee;padding-bottom:3px}
.sub{color:#666;font-size:12.5px} table{border-collapse:collapse;width:100%;font-size:13px} th,td{padding:3px 6px;border-bottom:1px solid #eee;text-align:right}
th:first-child,td:first-child{text-align:left} td.l,th.l{text-align:left} .warn{background:#fff4e5;border-left:4px solid #f0a020;padding:6px 9px;margin:6px 0}
.note{color:#555;font-size:12.5px} .profile{width:100%;height:auto;background:#fafafa;border:1px solid #eee}
.profile .grid{stroke:#e4e4e4} .profile .ax{font-size:10px;fill:#777} .profile .dl{font-size:11px;fill:#333}
.profile .daysep{stroke:#999;stroke-dasharray:3 3} .profile .h2o{fill:#1e88e5} .profile .crux{fill:#c62828}
.sw{display:inline-block;width:12px;height:12px;border-radius:2px;vertical-align:-1px;margin-right:4px}
.pin{font:bold 11px system-ui;color:#fff;border-radius:10px;text-align:center;line-height:18px;border:2px solid #fff;box-shadow:0 0 2px #000}
.legend{background:#fff;padding:6px 8px;border-radius:4px;font-size:12px;line-height:1.5;box-shadow:0 0 3px rgba(0,0,0,.3)}
a{color:#1565c0}
.bm-box{background:#fff;border-radius:5px;box-shadow:0 1px 5px rgba(0,0,0,.4);font:12px/1.35 system-ui,sans-serif;width:300px;max-width:calc(100vw - 70px)}
.bm-head{all:unset;box-sizing:border-box;display:block;width:100%;padding:7px 9px;cursor:pointer}
.bm-head:hover{background:#f4f4f4} .bm-caret{float:right;color:#666}
.bm-list{display:none;max-height:60vh;overflow:auto;padding:0 9px 8px;border-top:1px solid #eee}
.bm-box.open .bm-list{display:block} .bm-box.open .bm-caret{transform:rotate(180deg)}
.bm-status{color:#c62828;padding:0 9px} .bm-status:empty{display:none}
.bm-group{font-weight:600;color:#555;margin:9px 0 3px;text-transform:uppercase;font-size:10.5px;letter-spacing:.04em}
.bm-item{padding:5px 6px;border-radius:4px;margin:2px 0} .bm-item.sel{background:#e8f0fe}
.bm-item label{cursor:pointer} .bm-off{opacity:.65} .bm-off label{cursor:default}
.bm-why{color:#333;margin:2px 0 0 20px} .bm-detail{display:none;color:#555;margin:4px 0 0 20px}
.bm-item.show .bm-detail{display:block} .bm-credit{font-size:11px;color:#777}
.bm-tag{font-size:10px;background:#eee;border-radius:3px;padding:0 4px;color:#555}
.bm-date{display:none;margin:5px 0 0 20px} .bm-item.sel .bm-date{display:block}
.bm-date input{font:inherit;width:125px} .bm-date button{font:inherit;padding:1px 6px}
.bm-dates{margin-top:4px;color:#555} .bm-dates a{white-space:nowrap;margin-right:6px} .bm-dates a.sel{font-weight:700;color:#000}
"""


def write_html(path: Path, title, area, grid, trip, settings, tiles_rel, tiles_info, leaflet_rel,
               trails_geojson=None, alts=(), alt_rows=(), research=(), detours=(), extras=None):
    """extras (optional): dict with
      days_extra   {day: dict(date, sun, weather_flags, land)} for the day table
      sections     HTML for the logistics sections (dates, weather, permits, stock, shuttle, tracks)
      overlays     dict name -> GeoJSON FeatureCollection with a 'style' property per layer
    """
    extras = extras or {}
    dx = extras.get("days_extra", {})
    P = trip.profile
    gj = trip_geojson(grid, trip, [a for a in alts])
    total_mi = P.dist[-1] / M_PER_MI
    g_all, l_all = P.gain_loss(0, len(P.z) - 1)
    off = 100 * (1 - P.on_trail.mean())
    rows = []
    for d in trip.days:
        col = DAY_COLORS[(d["day"] - 1) % len(DAY_COLORS)]
        camp = d.get("camp")
        x = dx.get(d["day"], {})
        extra_cells = ""
        if dx:
            sun = x.get("sun") or {}
            wf = x.get("weather")
            wtxt = ("<span style='color:#c62828'>" + html.escape(", ".join(wf)) + "</span>") if wf else (
                "ok" if wf == [] else "<span class='note'>no forecast</span>")
            extra_cells = (f"<td class='l'>{html.escape(x.get('date_label', ''))}</td>"
                           f"<td class='l'>{html.escape(sun.get('sunrise', ''))}&ndash;{html.escape(sun.get('sunset', ''))}</td>"
                           f"<td class='l'>{wtxt}</td>")
        flag = (" &#128204;" if d.get("pinned_camp") else "")
        rows.append(f"<tr><td><span class='sw' style='background:{col}'></span>Day {d['day']}</td>{extra_cells}"
                    f"<td>{d['miles']:.1f}</td><td>+{d['gain_ft']:,.0f} / -{d['loss_ft']:,.0f}</td>"
                    f"<td>{d['hours']:.1f}</td><td>{d['off_trail_pct']:.0f}%</td><td>{d['pack_lb']:.0f}</td>"
                    f"<td class='l'>{html.escape(camp['label']) + ' (' + format(camp['elev_ft'], ',.0f') + ' ft)' + flag if camp else 'Exit'}</td></tr>")
        if x.get("land"):
            rows.append(f"<tr><td></td><td class='l note' colspan='{9 if dx else 6}'>{html.escape(x['land'])}</td></tr>")
    warn = "".join(f"<div class='warn'>{html.escape(w)}</div>" for w in trip.warnings)
    water_rows = "".join(f"<tr><td>{w['mile']:.1f}</td><td class='l'>{html.escape(w['name'])}</td></tr>" for w in trip.water)
    crux_rows = []
    for c in trip.cruxes:
        q, links = trip_report_searches(c["label"] if not c["label"][0].isdigit() else c["label"], area.get("region", ""))
        lk = " ".join(f"<a href='{u}' target='_blank' rel='noopener'>{html.escape(n)}</a>" for n, u in links)
        crux_rows.append(f"<tr><td>{c['mile']:.1f}</td><td class='l'>{html.escape(c['label'])}</td>"
                         f"<td>{c['elev_ft']:,.0f}</td><td>{c['max_slope']:.0f}&deg;</td><td class='l'>{c['guess']}</td>"
                         f"<td class='l'>{lk}</td></tr>")
    res_rows = []
    for place in research:
        q, links = trip_report_searches(place, area.get("region", ""))
        lk = " ".join(f"<a href='{u}' target='_blank' rel='noopener'>{html.escape(n)}</a>" for n, u in links)
        res_rows.append(f"<tr><td class='l'>{html.escape(place)}</td><td class='l'>{lk}</td></tr>")
    alt_html = ""
    if alt_rows:
        alt_html = ("<h2>Other ways through</h2><p class='note'>Same waypoints, forced away from the main line. "
                    "Gray dashed lines on the map.</p><table><tr><th class='l'>Route</th><th>Miles</th><th>Gain ft</th>"
                    "<th>Moving h</th><th>Off-trail</th><th>Max slope</th></tr>"
                    + "".join(f"<tr><td class='l'>{r['name']}</td><td>{r['miles']:.1f}</td><td>{r['gain_ft']:,.0f}</td>"
                              f"<td>{r['hours']:.1f}</td><td>{r['off']:.0f}%</td><td>{r['max_slope']:.0f}&deg;</td></tr>"
                              for r in alt_rows) + "</table>")
    det_html = ""
    if detours:
        det_html = ("<h2>Places within reach that this route skips</h2><p class='note'>Named lakes and passes, ranked by the "
                    "extra moving time to add each as a stop. A starting point for routes you might not have considered.</p>"
                    "<table><tr><th class='l'>Place</th><th class='l'>Type</th><th>Side trip, h</th></tr>"
                    + "".join(f"<tr><td class='l'>{html.escape(d['name'])}</td><td class='l'>{'pass' if d['cls'] == 'Gap' else 'lake'}</td>"
                              f"<td>+{d['extra_h']:.1f}</td></tr>" for d in detours) + "</table>")
        for d in detours:
            gj["features"].append({"type": "Feature", "properties": {"kind": "detour",
                                   "text": f"{html.escape(d['name'])}: about {d['extra_h']:.1f} h out and back from the route"},
                                   "geometry": {"type": "Point", "coordinates": [d["lon"], d["lat"]]}})
    s = settings
    settings_html = (f"Target {s.miles_per_day:g} flat-trail miles/day at {s.flat_trail_mph:g} mph; 1,000 ft of climbing = "
                     f"{s.climb_miles_per_1000ft:g} flat miles; off-trail speed {s.off_trail_speed_factor:.0%} of trail speed on easy ground; "
                     f"max class {s.max_class}; body {s.body_weight_lb:g} lb, base pack {s.base_weight_lb:g} lb, food "
                     f"{s.food_lb_per_day:g} lb/day, water {s.water_lb:g} lb; acclimatization {'on' if s.acclimatize else 'off'}.")
    maxz = tiles_info.get("maxzoom", 15) if tiles_info else 15
    minz = tiles_info.get("minzoom", 12) if tiles_info else 12
    trails_js = json.dumps(trails_geojson) if trails_geojson else "null"
    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>
<link rel="stylesheet" href="{leaflet_rel}/leaflet.css"><script src="{leaflet_rel}/leaflet.js"></script>
<style>{CSS}</style></head><body><div id="wrap"><div id="map"></div><div id="side">
<h1>{html.escape(title)}</h1>
<div class="sub">{html.escape(area.get('title', ''))}. Built {datetime.now():%b %d, %Y} from free USGS data. Pick topo or satellite imagery with the Base map button on the map.</div>
<h2>Summary</h2>
<p><b>{total_mi:.1f} miles</b>, +{g_all * FT_PER_M:,.0f} ft / -{l_all * FT_PER_M:,.0f} ft, {len(trip.days)} day{"s" if len(trip.days) != 1 else ""},
about {P.t[-1] / 3600:.1f} hours moving, {off:.0f}% off trail.</p>
{('<p class="note">' + html.escape(trip.scale_note) + '</p>') if trip.scale_note else ''}
{warn}
{extras.get("pre_table", "")}
<table><tr><th class="l">Day</th>{'<th class="l">Date</th><th class="l">Sun</th><th class="l">Weather</th>' if dx else ''}<th>Miles</th><th>Gain/loss ft</th><th>Moving h</th><th>Off-trail</th><th>Pack lb</th><th class="l">Camp</th></tr>
{''.join(rows)}</table>
<p class="note">Moving hours exclude breaks. {html.escape(extras.get("shape_note", ""))} &#128204; = a camp you chose.</p>
{extras.get("sections", "")}
<h2>Elevation</h2>{profile_svg(trip)}
<p class="note">Green C: camps. Orange L: lunch. Blue dots: perennial water near the route. Red !: passes and steep spots to verify. Purple dots: places within reach.</p>
<h2>Passes and steep spots to verify</h2>
<p class="note">Class guesses come from slope on a 10 m elevation model, which smooths short cliffs and chutes. Treat them as a
reason to look, not as a rating. Search links open trip reports.</p>
<table><tr><th>Mile</th><th class="l">Where</th><th>Elev ft</th><th>Max slope</th><th class="l">Guess</th><th class="l">Trip reports</th></tr>
{''.join(crux_rows) or '<tr><td colspan=6 class="l">None flagged</td></tr>'}</table>
<h2>Water on the route</h2>
<p class="note">Perennial lakes and streams within about 330 ft of the line (USGS hydrography). Seasonal streams are on the map as hollow dots.</p>
<table><tr><th>Mile</th><th class="l">Source</th></tr>{water_rows}</table>
{alt_html}
{det_html}
<h2>Trip reports for the places on this route</h2>
<table>{''.join(res_rows)}</table>
<h2>Settings used</h2><p class="note">{html.escape(settings_html)}</p>
<h2>Limits of this prototype</h2>
<p class="note">Lakes, streams and trails come from USGS maps and can be out of date. The elevation model cannot see boulders,
brush, downed trees, snow or short cliffs. Water status is mapped, not observed. Always carry a map and compass and confirm
cruxes with trip reports before committing.</p>
</div></div>
<script>
{basemaps.basemaps_js()}
var map=L.map('map',{{zoomControl:true,maxZoom:19}});
var slope=L.tileLayer('{tiles_rel}/slope/{{z}}/{{x}}/{{y}}.png',{{minZoom:{minz},maxNativeZoom:{maxz},maxZoom:19,opacity:0.7}});
var gj={json.dumps(gj)};
var trails={trails_js};
var overlays={json.dumps(extras.get("overlays", {}))};
var routeLayer=L.layerGroup().addTo(map), altLayer=L.layerGroup().addTo(map), h2o=L.layerGroup().addTo(map), sea=L.layerGroup(), cx=L.layerGroup().addTo(map), sites=L.layerGroup().addTo(map), det=L.layerGroup();
function pin(txt,bg){{return L.divIcon({{className:'',html:'<div class="pin" style="background:'+bg+';width:'+(txt.length>2?30:22)+'px">'+txt+'</div>',iconSize:[22,22],iconAnchor:[11,11]}});}}
gj.features.forEach(function(f){{
  var p=f.properties,g=f.geometry;
  if(p.kind==='day'){{L.polyline(g.coordinates.map(c=>[c[1],c[0]]),{{color:'#fff',weight:7,opacity:.8}}).addTo(routeLayer);
     L.polyline(g.coordinates.map(c=>[c[1],c[0]]),{{color:p.color,weight:4}}).bindTooltip('Day '+p.day).addTo(routeLayer);}}
  else if(p.kind==='alt'){{L.polyline(g.coordinates.map(c=>[c[1],c[0]]),{{color:'#555',weight:3,dashArray:'6 6',opacity:.8}}).bindTooltip('Alternative '+p.n).addTo(altLayer);}}
  else{{var ll=[g.coordinates[1],g.coordinates[0]];
   if(p.kind==='camp')L.marker(ll,{{icon:pin('C'+p.day,'#2e7d32')}}).bindPopup(p.text).addTo(sites);
   else if(p.kind==='lunch')L.marker(ll,{{icon:pin('L'+p.day,'#ef6c00')}}).bindPopup(p.text).addTo(sites);
   else if(p.kind==='water')L.circleMarker(ll,{{radius:5,color:'#fff',weight:1.5,fillColor:'#1e88e5',fillOpacity:1}}).bindPopup(p.text).addTo(h2o);
   else if(p.kind==='seasonal')L.circleMarker(ll,{{radius:4,color:'#1e88e5',weight:1.5,fill:false}}).bindPopup(p.text).addTo(sea);
   else if(p.kind==='crux')L.marker(ll,{{icon:pin('!','#c62828')}}).bindPopup(p.text).addTo(cx);
   else if(p.kind==='detour')L.circleMarker(ll,{{radius:6,color:'#6a1b9a',weight:2,fillColor:'#ce93d8',fillOpacity:.9}}).bindPopup(p.text).addTo(det);}}
}});
var trailLayer=L.layerGroup();
if(trails)L.geoJSON(trails,{{style:{{color:'#6d4c41',weight:2,dashArray:'4 4'}}}}).addTo(trailLayer);
var extraLayers={{}};
Object.keys(overlays).forEach(function(k){{var o=overlays[k];var lyr=L.geoJSON(o.data,{{style:function(f){{return f.properties.style||o.style||{{}};}},
  pointToLayer:function(f,ll){{return L.marker(ll,{{icon:pin(f.properties.pin||'B',f.properties.color||'#455a64')}});}},
  onEachFeature:function(f,l){{if(f.properties.text)l.bindPopup(f.properties.text);else if(f.properties.name)l.bindTooltip(f.properties.name);}}}});
  if(o.on)lyr.addTo(map); extraLayers[k]=lyr;}});
var b=L.featureGroup(routeLayer.getLayers()).getBounds(); map.fitBounds(b.pad(0.08));
initBasemaps(map,{basemaps.basemaps_json(tiles_rel, minz, maxz)});
var lc=L.control.layers({{}},
 {{'Slope shading (offline)':slope,'Route':routeLayer,'Alternatives':altLayer,'Camps and lunch':sites,'Perennial water':h2o,'Seasonal streams':sea,'Passes and cruxes':cx,'Places within reach':det,'USGS trails':trailLayer}},{{collapsed:false}}).addTo(map);
Object.keys(extraLayers).forEach(function(k){{lc.addOverlay(extraLayers[k],k);}});
L.control.scale({{imperial:true,metric:false}}).addTo(map);
var lg=L.control({{position:'bottomleft'}});lg.onAdd=function(){{var d=L.DomUtil.create('div','legend');
d.innerHTML='<b>Slope</b> <span class="sw" style="background:#ffe600"></span>25&deg; <span class="sw" style="background:#ff9600"></span>30&deg; <span class="sw" style="background:#e61e1e"></span>35&deg; <span class="sw" style="background:#a01ec8"></span>40&deg; <span class="sw" style="background:#141414"></span>45&deg;+';return d;}};lg.addTo(map);
</script></body></html>"""
    path.write_text(doc, encoding="utf-8")


# ---------------------------------------------------------- overview PNG
def overview_png(path: Path, tiles_dir: Path, trip, alts=(), max_px=3000, maxzoom=15, slope=True):
    """Printable overview: stitched offline topo with the route, camps, water and cruxes."""
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image

    P = trip.profile
    lons = np.concatenate([P.lon] + [a.lon for a in alts])
    lats = np.concatenate([P.lat] + [a.lat for a in alts])
    w, e, s_, n = lons.min(), lons.max(), lats.min(), lats.max()
    padx, pady = (e - w) * 0.08 + 0.004, (n - s_) * 0.08 + 0.004
    w, e, s_, n = w - padx, e + padx, s_ - pady, n + pady

    def px(lon, lat, z):
        k = 256 * 2 ** z
        x = (np.asarray(lon) + 180.0) / 360.0 * k
        y = (1.0 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2.0 * k
        return x, y

    z = maxzoom
    while z > 10:
        x0, y0 = px(w, n, z)
        x1, y1 = px(e, s_, z)
        if max(x1 - x0, y1 - y0) <= max_px:
            break
        z -= 1
    x0, y0 = px(w, n, z)
    x1, y1 = px(e, s_, z)
    tx0, ty0, tx1, ty1 = int(x0 // 256), int(y0 // 256), int(x1 // 256), int(y1 // 256)
    canvas = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), "white")
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            f = tiles_dir / "topo" / str(z) / str(tx) / f"{ty}.jpg"
            if f.exists():
                canvas.paste(Image.open(f).convert("RGB"), ((tx - tx0) * 256, (ty - ty0) * 256))
            sf = tiles_dir / "slope" / str(z) / str(tx) / f"{ty}.png"
            if slope and sf.exists():
                ov = Image.open(sf).convert("RGBA")
                a = np.array(ov)
                a[..., 3] = (a[..., 3] * 0.55).astype(np.uint8)
                ov = Image.fromarray(a, "RGBA")
                canvas.paste(ov, ((tx - tx0) * 256, (ty - ty0) * 256), ov)
    ox, oy = tx0 * 256, ty0 * 256
    crop = (int(x0 - ox), int(y0 - oy), int(x1 - ox), int(y1 - oy))
    img = canvas.crop(crop)
    W, H = img.size
    fig = plt.figure(figsize=(W / 150, H / 150), dpi=150)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(img)
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis("off")

    def XY(lon, lat):
        x, y = px(lon, lat, z)
        return x - x0, y - y0

    for a in alts:
        X, Y = XY(a.lon, a.lat)
        ax.plot(X, Y, color="#444", lw=1.6, ls=(0, (4, 3)), alpha=0.85)
    for d in trip.days:
        i0, i1 = d["start_i"], d["end_i"]
        X, Y = XY(P.lon[i0:i1 + 1], P.lat[i0:i1 + 1])
        ax.plot(X, Y, color="white", lw=5, alpha=0.8, solid_capstyle="round")
        ax.plot(X, Y, color=DAY_COLORS[(d["day"] - 1) % len(DAY_COLORS)], lw=2.6, solid_capstyle="round")
    for wtr in trip.water:
        X, Y = XY(wtr["lon"], wtr["lat"])
        ax.plot(X, Y, "o", ms=5, mfc="#1e88e5", mec="white", mew=1)
    for c in trip.cruxes:
        X, Y = XY(c["lon"], c["lat"])
        ax.plot(X, Y, "^", ms=10, mfc="#c62828", mec="white", mew=1.2)
    for d in trip.days:
        for key, col, lab in (("camp", "#2e7d32", "C"), ("lunch", "#ef6c00", "L")):
            if key in d:
                X, Y = XY(d[key]["lon"], d[key]["lat"])
                ax.text(X, Y, f"{lab}{d['day']}", color="white", fontsize=8, fontweight="bold", ha="center", va="center",
                        bbox=dict(boxstyle="round,pad=0.25", fc=col, ec="white", lw=1))
    X, Y = XY(P.lon[0], P.lat[0])
    ax.text(X, Y, "Start", color="white", fontsize=8, fontweight="bold", ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.25", fc="black", ec="white", lw=1))
    X, Y = XY(P.lon[-1], P.lat[-1])
    ax.text(X, Y, "End", color="white", fontsize=8, fontweight="bold", ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.25", fc="black", ec="white", lw=1))
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return z
