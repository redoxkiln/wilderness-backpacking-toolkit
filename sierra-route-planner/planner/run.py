"""Plan one trip: route, days, camps, logistics, and every output file.

plan_trip.py (a new plan) and revise.py (change a plan and see what changed)
both call run().
"""
from __future__ import annotations

import copy
import html
import json
import os
import shutil
import time
from pathlib import Path

import numpy as np

from . import cost, export, fetch, lands, logistics, router, sun, terrain, tracks, trip as tripmod, weather
from .names import Names
from .settings import FT_PER_M, M_PER_MI, TripSettings

ROOT = Path(__file__).resolve().parent.parent


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.floating):
        return round(float(o), 6)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def area_settings(area_name, base=None):
    """Settings with the area's own defaults (areas/<area>.prefs.json) applied."""
    s = base or TripSettings()
    p = ROOT / "areas" / f"{area_name}.prefs.json"
    if p.exists():
        prefs = json.loads(p.read_text(encoding="utf-8"))
        s.update({k: v for k, v in prefs.items() if not k.startswith("_")})
    return s


def _resolve(names, ref, txt):
    try:
        return names.resolve(txt)
    except KeyError as e:
        th = logistics.find_trailhead(txt, ref)
        if th and th.get("lat") is not None:
            return th["lon"], th["lat"], th["name"]
        raise SystemExit(e.args[0])


def _shift_for_walking(s: TripSettings, offset: int) -> TripSettings:
    """Day numbers you give are trip days; with a pack-in day, walking day 1 is trip day 2."""
    if not offset:
        return s
    w = copy.deepcopy(s)
    if w.longest_day not in (None, -1):
        w.longest_day = w.longest_day - offset if w.longest_day > offset else None
    if w.shortest_day not in (None, -1):
        w.shortest_day = w.shortest_day - offset if w.shortest_day > offset else None
    if w.day_weights:
        w.day_weights = w.day_weights[offset:]
    w.day_hours = {str(int(k) - offset): v for k, v in w.day_hours.items() if int(k) > offset}
    if w.days:
        w.days = max(1, w.days - offset)
    return w


def shape_note(s: TripSettings):
    parts = []
    if s.day_shape == "even":
        parts.append("Day shape: even (every day the same effort).")
    else:
        body = "pack weight (shorter early, longer as food is eaten)"
        if s.acclimatize:
            body += ", altitude on days 1-2"
        if s.fatigue_per_day:
            body += f", {s.fatigue_per_day:.0%} less per day after day 2 for tiredness (up to {s.fatigue_max:.0%})"
        if s.fresh_start != 1:
            body += f", day 1 x{s.fresh_start:g} for being fresh"
        parts.append(f"Day shape: {s.day_shape}. Based on {body}.")
    lng = {"big-first": 1, "big-last": -1}.get(s.day_shape, s.longest_day)
    sht = {"easy-first": 1, "easy-last": -1}.get(s.day_shape, s.shortest_day)
    if s.longest_day is not None:
        lng = s.longest_day
    if s.shortest_day is not None:
        sht = s.shortest_day
    if lng is not None:
        parts.append(f"Longest day: {'the last day' if lng == -1 else f'day {lng}'} (+{s.shape_strength:.0%}).")
    if sht is not None:
        parts.append(f"Shortest day: {'the last day' if sht == -1 else f'day {sht}'} (-{s.shape_strength:.0%}).")
    if s.day_weights:
        parts.append("Your day factors: " + ", ".join(f"{x:g}" for x in s.day_weights) + ".")
    if s.day_hours:
        parts.append("Fixed day lengths: " + ", ".join(f"day {k} {v:g} h" for k, v in s.day_hours.items()) + ".")
    if s.max_day_hours:
        parts.append(f"No day over {s.max_day_hours:g} h moving.")
    return " ".join(parts)


def run(req: dict, s: TripSettings, out: Path, fetch_weather=False, online=False, log=print):
    """req: dict(area, start, via, end, loop, name, gps_prefix, alternatives).
    Writes all outputs into out and returns the trip record (trip.json)."""
    area_name = req["area"]
    area = json.loads((ROOT / "areas" / f"{area_name}.json").read_text(encoding="utf-8"))
    adir = ROOT / "areas" / area_name
    if not (adir / "grid.npz").exists():
        raise SystemExit(f"Area '{area_name}' is not built yet. Run: python build_area.py {area_name}")
    ref = lands.load_reference()
    g = terrain.Grid.load(adir / "grid.npz")
    names = Names(adir / "names.csv")
    title = req.get("name") or f"{req['start']} to {req.get('end') or req['start']}"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    notes = []

    # ---- OpenStreetMap trails count as trails when downloaded
    if s.use_osm_trails:
        m = tracks.osm_trail_mask(adir, g)
        if m is not None:
            g.layers["trail"] = ((g.layers["trail"] > 0) | m).astype(np.uint8)
            notes.append("OpenStreetMap paths are treated as trails.")

    # ---- horse or mule pack-in
    pack, day_offset = None, 0
    start = req["start"]
    if s.pack_in:
        pack = logistics.pack_in_plan(s.pack_in, ref)
        if start and logistics._loose(start) != logistics._loose(pack["drop"]):
            notes.append(f"Walking starts at the pack drop ({pack['drop']}), not at {start}.")
        start = pack["drop"]
        day_offset = 0 if pack["hike_same_day"] else 1

    # ---- imported tracks
    masks = tracks.track_masks(adir, g, s)
    extra = {k: masks[k] for k in ("evidence", "prefer", "avoid")}
    log("Building the terrain cost graph")
    G = cost.build_graph(g, s, extra)
    G_true = cost.build_graph(g, s, dict(evidence=masks["evidence"], prefer=masks["prefer"])) if masks["avoid"].any() else G
    R = router.Router(g, G)

    stops = [start] + list(req.get("via") or []) + ([start] if req.get("loop") else [req["end"]] if req.get("end") else [])
    if len(stops) < 2:
        raise SystemExit("Give an end, a via stop or a loop.")
    nodes, labels, stop_ll = [], [], []
    for txt in stops:
        lon, lat, lab = _resolve(names, ref, txt)
        r, c = g.lonlat_to_rc(lon, lat)
        if not (0 <= r < g.shape[0] and 0 <= c < g.shape[1]):
            raise SystemExit(f"'{txt}' is outside the area.")
        nodes.append(R.node(R.snap(int(r), int(c))))
        labels.append(lab)
        stop_ll.append((lon, lat))
    log("Routing: " + " > ".join(labels))
    p, ts, _ = R.route(nodes)
    if G_true is not G:
        ts = tripmod.path_times(G_true, p)
    P = tripmod.make_profile(g, p, ts)

    # ---- camps you chose (trip night numbers)
    pins = {}
    for k, place in (s.camps or {}).items():
        night = int(k)
        lon, lat, lab = _resolve(names, ref, place)
        x, y = __import__("pyproj").Transformer.from_crs(4326, g.crs, always_xy=True).transform(lon, lat)
        px, py = g.rc_to_xy(P.rows, P.cols)
        dd = np.hypot(px - x, py - y)
        i = int(np.argmin(dd))
        if dd[i] > 800:
            notes.append(f"The camp you chose for night {night} ({lab}) is {dd[i] / M_PER_MI:.1f} mi from the route; "
                         f"add it as a via stop to route through it. Using the nearest point on the route.")
        wd = night - day_offset
        if wd >= 1:
            pins[wd] = i
        else:
            notes.append(f"Night {night} is the pack-in night; the camp there is the drop point.")

    sw = _shift_for_walking(s, day_offset)
    T = tripmod.plan_trip(g, P, sw, names, pins=pins, day_offset=day_offset)
    T.warnings = notes + T.warnings + (pack["warnings"] if pack else [])
    n_trip_days = len(T.days) + day_offset

    # ---- alternatives
    alts, alt_rows, used = [], [], p
    for _k in range(int(req.get("alternatives", 2))):
        try:
            (ap_nodes, _, _), G_pen = R.alternative(used, nodes)
        except RuntimeError:
            break
        if np.isin(ap_nodes, p).mean() > 0.85:
            continue
        AP = tripmod.make_profile(g, ap_nodes, tripmod.path_times(G_true, ap_nodes))
        gn, _ = AP.gain_loss(0, len(AP.z) - 1)
        alts.append(AP)
        alt_rows.append(dict(name=f"Alternative {len(alts)}", miles=AP.dist[-1] / M_PER_MI, gain_ft=gn * FT_PER_M,
                             hours=AP.t[-1] / 3600, off=100 * (1 - AP.on_trail.mean()), max_slope=float(AP.slope.max())))
        used = np.concatenate([used, ap_nodes])
        R.G = G_pen
    R.G = G
    gm, lm = P.gain_loss(0, len(P.z) - 1)
    alt_rows.insert(0, dict(name="Main route", miles=P.dist[-1] / M_PER_MI, gain_ft=gm * FT_PER_M,
                            hours=P.t[-1] / 3600, off=100 * (1 - P.on_trail.mean()), max_slope=float(P.slope.max())))

    budget_h = s.miles_per_day / s.flat_trail_mph
    touched = set(labels) | {w["name"] for w in T.water}
    detours = [d for d in router.detour_candidates(R, p, names, g, max_extra_h=budget_h, limit=20)
               if d["name"] not in touched][:12]
    research = [l for l in labels if not l[0].isdigit()]
    for c in T.cruxes:
        if c["label"] and not c["label"][0].isdigit() and c["label"] not in research:
            research.append(c["label"])
    for w in T.water:
        if w["name"] != "unnamed water" and w["name"] not in research and len(research) < 14:
            research.append(w["name"])

    # ---- land managers and boundary crossings
    LD = lands.Lands(adir, g)
    segs, crossings = LD.along(P, T.days)
    day_land = {}
    for d in T.days:
        units = []
        for sg in segs:
            if sg["end_mile"] >= P.dist[d["start_i"]] / M_PER_MI and sg["start_mile"] <= P.dist[d["end_i"]] / M_PER_MI:
                if sg["label"] not in units:
                    units.append(sg["label"])
        cr = [c for c in crossings if c["day"] == d["day"]]
        txt = " then ".join(units)
        if cr:
            txt += ". Crosses: " + "; ".join(f"into {c['to']} at mile {c['mile']:.1f}" for c in cr)
        day_land[d["day"]] = txt
        if "camp" in d:
            d["camp"]["land"] = LD.at(g, d["camp"]["lon"], d["camp"]["lat"])

    # ---- trailheads, permits, shuttle
    entry_th = logistics.find_trailhead(s.entry_trailhead, ref) if s.entry_trailhead else None
    if not entry_th and pack:
        entry_th = logistics.find_trailhead(pack["trailhead"].split("(")[0], ref)
    if not entry_th:
        entry_th = logistics.nearest_trailhead(*stop_ll[0], ref)
    exit_th = logistics.find_trailhead(s.exit_trailhead, ref) if s.exit_trailhead else None
    if not exit_th:
        exit_th = entry_th if req.get("loop") else logistics.nearest_trailhead(*stop_ll[-1], ref)
    # a trailhead named without coordinates in the reference: use the route's own end points
    if entry_th and entry_th.get("lat") is None:
        entry_th = dict(entry_th, lon=stop_ll[0][0], lat=stop_ll[0][1], coords_from_route=True)
    if exit_th and exit_th.get("lat") is None:
        exit_th = dict(exit_th, lon=stop_ll[-1][0], lat=stop_ll[-1][1], coords_from_route=True)
    entry_unit = ""
    if entry_th and entry_th.get("lat") is not None:
        entry_unit = LD.at(g, entry_th["lon"], entry_th["lat"])
    if not entry_unit and segs:
        entry_unit = segs[0]["wilderness"] or segs[0]["manager"]
    crossed = []
    for sg in segs:
        for u in (sg["wilderness"], sg["manager"]):
            if u and u not in crossed:
                crossed.append(u)
    entry_wild = entry_unit.split(" / ")[-1] if entry_unit else ""
    permits = logistics.permit_plan(entry_wild, crossed, entry_th, ref)
    in_yosemite = any("Yosemite" in u for u in crossed)
    if in_yosemite and not entry_wild.startswith("Yosemite"):
        T.warnings.append("The route enters Yosemite: bear canisters are required there (hanging food is illegal).")
    if in_yosemite:
        off_pct = 100 * (1 - P.on_trail.mean())
        if s.group_size > 8 and off_pct > 5:
            T.warnings.append(f"Yosemite limits groups to 8 for travel more than 1/4 mile off trail; your group is {s.group_size}.")
        for d in T.days:
            c = d.get("camp")
            if c and "Yosemite" in c.get("land", "") and any(n in (c.get("water_name") or "") for n in ("Kibbie", "Eleanor")):
                T.warnings.append(f"Night {d['day']} camp is at {c['water_name']} in Yosemite: Stanislaus says an overnight there "
                                  "needs a (free) Yosemite permit, from Groveland Ranger District.")
    cache_p = ROOT / "data" / "drive_cache.json"
    cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.exists() else {}
    shuttle = None
    if not req.get("loop"):
        shuttle = logistics.shuttle_plan(entry_th, exit_th, ref, cache, online)
        if online:
            cache_p.write_text(json.dumps(cache, indent=1), encoding="utf-8")
        if shuttle and shuttle.get("loop"):
            shuttle = None

    # ---- dates, sunrise and sunset, daylight
    start_date = sun.parse_date(s.start_date)
    days_extra = {}
    if start_date:
        from datetime import timedelta
        for td in range(1, n_trip_days + 1):
            dd = start_date + timedelta(days=td - 1)
            dw = next((d for d in T.days if d["day"] == td), None)
            if dw:
                mid = (dw["start_i"] + dw["end_i"]) // 2
                lat, lon = float(P.lat[mid]), float(P.lon[mid])
            else:
                lon, lat = stop_ll[0]
            st = sun.sun_times(dd, lat, lon)
            days_extra[td] = dict(date=dd.isoformat(), date_label=f"{dd:%a %b} {dd.day}", sun=st)
            if dw:
                dw["date"], dw["sun"] = dd.isoformat(), st
                need = dw["hours"] + s.break_hours_per_day
                if st["daylight_h"] and need > st["daylight_h"] - 1.0:
                    T.warnings.append(f"Day {td} needs about {need:.1f} h with breaks; daylight is {st['sunrise']} to "
                                      f"{st['sunset']} ({st['daylight_h']:.1f} h). Start early or shorten the day.")

    # ---- weather (NWS), fetched now or the last saved pull
    wpath = out / "weather.json"
    wrec = None
    if fetch_weather:
        pts = [dict(name="Start", lat=float(P.lat[0]), lon=float(P.lon[0]), elev_ft=float(P.z[0] * FT_PER_M))]
        for d in T.days:
            if "camp" in d:
                pts.append(dict(name=f"Night {d['day']} camp", lat=d["camp"]["lat"], lon=d["camp"]["lon"], elev_ft=d["camp"]["elev_ft"]))
        hi = int(np.argmax(P.z))
        pts.append(dict(name="High point", lat=float(P.lat[hi]), lon=float(P.lon[hi]), elev_ft=float(P.z[hi] * FT_PER_M)))
        log("Getting the National Weather Service forecast and alerts")
        wrec = weather.fetch(pts)
        wpath.write_text(json.dumps(wrec, indent=1), encoding="utf-8")
        if wrec["errors"] and not wrec["points"]:
            T.warnings.append("Could not reach the National Weather Service: " + wrec["errors"][0])
    elif wpath.exists():
        wrec = weather.load(wpath)
    wdays = []
    if wrec and start_date:
        wdays = weather.by_day(wrec, start_date, n_trip_days)
        for td, wd in enumerate(wdays, start=1):
            days_extra.setdefault(td, {})["weather"] = wd["flags"] if (wd["forecast"] or wd["flags"]) else None
            if wd["flags"]:
                T.warnings.append(f"Weather, day {td} ({wd['date']}): " + ", ".join(wd["flags"]) + ".")
        for a in wrec.get("alerts", []):
            T.warnings.append(f"Active NWS alert: {a['event']} ({a.get('headline') or ''})")
    for td, txt in day_land.items():
        days_extra.setdefault(td, {})["land"] = txt

    overlap = tracks.overlap_report(P, masks, g) if masks["per"] else []

    # ---- outputs
    lib = out / "lib"
    if not lib.exists():
        shutil.copytree(fetch.ensure_leaflet(), lib)
    tiles_dir = adir / "tiles"
    info = json.loads((tiles_dir / "info.json").read_text(encoding="utf-8")) if (tiles_dir / "info.json").exists() else {}
    tiles_rel = Path(os.path.relpath(tiles_dir, out))
    trails = json.loads((adir / "trails.geojson").read_text(encoding="utf-8")) if (adir / "trails.geojson").exists() else None
    export.write_gpx(out / "route.gpx", title, g, T, labels, req.get("gps_prefix"))
    if alts:
        export.write_alternatives_gpx(out / "alternatives.gpx", title, g, alts)
    elif (out / "alternatives.gpx").exists():
        (out / "alternatives.gpx").unlink()
    (out / "trip.geojson").write_text(json.dumps(export.trip_geojson(g, T, alts)), encoding="utf-8")

    summary_text = logistics.trip_summary_text(
        title, start_date, n_trip_days, s.group_size, entry_th, exit_th, pack,
        ([dict(night=1, date=days_extra.get(1, {}).get("date"), where=f"{pack['drop']} (pack drop)",
               elev_ft=float(P.z[0] * FT_PER_M), lat=float(P.lat[0]), lon=float(P.lon[0]),
               land=LD.at(g, float(P.lon[0]), float(P.lat[0])))] if pack and day_offset else [])
        + [dict(night=d["day"], date=d.get("date"), where=d["camp"]["label"], elev_ft=d["camp"]["elev_ft"],
                lat=d["camp"]["lat"], lon=d["camp"]["lon"], land=d["camp"].get("land", "")) for d in T.days if "camp" in d],
        crossings, permits, 100 * (1 - P.on_trail.mean()))

    record = dict(title=title, area=area_name, stops=labels, request=req, day_offset=day_offset,
                  days=T.days, water=T.water, cruxes=T.cruxes, warnings=T.warnings, detours=detours,
                  totals=dict(miles=P.dist[-1] / M_PER_MI, gain_ft=gm * FT_PER_M, hours=P.t[-1] / 3600,
                              off_trail_pct=100 * (1 - P.on_trail.mean())),
                  land_segments=segs, crossings=crossings, entry_trailhead=entry_th, exit_trailhead=exit_th,
                  permits=dict(issuer=(permits["issuing"] or {}).get("manager"),
                               areas=[a["name"] for a in permits["areas"]], retrieved=permits["retrieved"]),
                  pack_in=pack, shuttle=shuttle, tracks_overlap=overlap, track_roles=masks["roles"],
                  weather=dict(fetched=wrec.get("fetched_at") if wrec else None, days=wdays),
                  shape=shape_note(s), effort_scale=T.effort_scale)

    sections = logistics_html(record, permits, summary_text, wrec, area)
    overlays = make_overlays(adir, masks, crossings, pack, ref, P, entry_th, exit_th)
    export.write_html(out / "map.html", title, area, g, T, s, tiles_rel.as_posix(), info, "lib",
                      trails, alts, alt_rows if alts else (), research, detours,
                      extras=dict(days_extra=days_extra, sections=sections, overlays=overlays,
                                  shape_note=shape_note(s), pre_table=pre_table(record)))
    (out / "settings.json").write_text(s.to_json(), encoding="utf-8")
    (out / "request.json").write_text(json.dumps(req, indent=1), encoding="utf-8")
    queue = [{"place": pl, "region": area.get("region", ""),
              "query": f'"{pl}" {area.get("region", "")} cross-country trip report'} for pl in research]
    (out / "research_queue.json").write_text(json.dumps(queue, indent=2), encoding="utf-8")
    write_plan_md(out / "plan.md", title, area, T, s, alt_rows if alts else [], labels, detours, record, days_extra)
    write_permit_md(out / "permit.md", title, record, permits, summary_text)
    if (tiles_dir / "topo").exists():
        export.overview_png(out / "overview.png", tiles_dir, T, alts, maxzoom=info.get("maxzoom", 15))
    (out / "trip.json").write_text(json.dumps(jsonable(record), indent=1), encoding="utf-8")

    log(f"\n{title}: {P.dist[-1] / M_PER_MI:.1f} mi, +{gm * FT_PER_M:,.0f} ft, {n_trip_days} days "
        f"({len(T.days)} walking), {P.t[-1] / 3600:.1f} h moving, {100 * (1 - P.on_trail.mean()):.0f}% off trail")
    if pack and day_offset:
        log(f"  Day 1: pack in with {pack['station']} to {pack['drop']}")
    for d in T.days:
        log(f"  Day {d['day']}: {d['miles']:.1f} mi, +{d['gain_ft']:,.0f}/-{d['loss_ft']:,.0f} ft, {d['hours']:.1f} h, "
            f"pack {d['pack_lb']:.0f} lb" + (f", camp {d['camp']['label']}" if "camp" in d else ", out"))
    for w in T.warnings:
        log("  ! " + w)
    log(f"Done in {time.time() - t0:.0f} s. Open {out / 'map.html'}")
    return jsonable(record)


# ------------------------------------------------------------------ HTML bits
def _e(x):
    return html.escape(str(x if x is not None else ""))


def pre_table(rec):
    p = rec.get("pack_in")
    if p and rec.get("day_offset"):
        return (f"<p><b>Day 1:</b> pack in with {_e(p['station'])} to {_e(p['drop'])}"
                + (f" ({p['miles']:g} mi by trail, published)" if p.get("miles") else "") + ". Walking starts day 2.</p>")
    return ""


def logistics_html(rec, permits, summary_text, wrec, area):
    H = []
    # weather
    if wrec:
        H.append(f"<h2>Weather</h2><p class='note'>National Weather Service forecast, {_e(weather.age_text(wrec))}. "
                 "Run <code>python weather.py</code> on the trip folder for a fresh one. The forecast reaches about 7 days ahead.</p>")
        for wd in rec["weather"]["days"]:
            if wd["forecast"]:
                fl = ", ".join(wd["flags"]) or "nothing flagged"
                H.append(f"<p><b>{_e(wd['date'])}</b>: <span style='color:{'#c62828' if wd['flags'] else '#2e7d32'}'>{_e(fl)}</span><br>"
                         + "<br>".join(f"<span class='note'>{_e(x)}</span>" for x in wd["lines"]) + "</p>")
        if not any(wd["forecast"] for wd in rec["weather"]["days"]):
            H.append("<p class='note'>No forecast covers the trip dates yet.</p>")
    # lands and permits
    if rec["land_segments"]:
        H.append("<h2>Land managers and boundaries</h2><table><tr><th>Miles</th><th class='l'>Land</th><th class='l'>Agency</th></tr>"
                 + "".join(f"<tr><td>{s['start_mile']:.1f}&ndash;{s['end_mile']:.1f}</td><td class='l'>{_e(s['label'])}</td>"
                           f"<td class='l'>{_e(s['agency'])}</td></tr>" for s in rec["land_segments"]) + "</table>")
        if rec["crossings"]:
            H.append("<p><b>Boundary crossings:</b> " + "; ".join(
                f"day {c['day']}, mile {c['mile']:.1f}: into {_e(c['to'])}" for c in rec["crossings"]) + "</p>")
    iss = permits.get("issuing")
    if iss or permits["areas"]:
        H.append("<h2>Permit</h2>")
        if iss:
            H.append(f"<p><b>Issued by:</b> {_e(iss['manager'])}, the agency of your entry trailhead "
                     f"({_e((rec.get('entry_trailhead') or {}).get('name', 'not set'))}).</p>"
                     f"<p class='note'>{_e(iss['permit_issuer_rule'])}</p>"
                     f"<p><b>Quota:</b> {_e(iss.get('quota'))}<br><b>How to get it:</b> {_e(iss.get('reservation'))}</p>"
                     + "<p>" + " ".join(f"<a href='{_e(u)}' target='_blank' rel='noopener'>{_e(u.split('//')[-1][:60])}</a><br>"
                                        for u in iss.get("official_pages", [])) + "</p>")
        for pa in permits["areas"]:
            H.append(f"<details><summary><b>{_e(pa['name'])}</b> rules on your route</summary>"
                     f"<p class='note'><b>Group size:</b> {_e(pa.get('group_size_limit'))}<br><b>Food storage:</b> {_e(pa.get('food_storage'))}"
                     f"<br><b>Fires:</b> {_e(pa.get('fire_permit'))}<br>{_e(pa.get('notes'))}</p></details>")
        H.append(f"<p class='note'>Facts read from official pages on {_e(permits['retrieved'])}. Rules change: confirm on the "
                 "official page before you go. This planner never reserves, pays or signs in for you.</p>"
                 f"<p><b>Trip summary to paste into a permit application:</b></p><pre style='white-space:pre-wrap;font-size:12px;"
                 f"background:#f6f6f6;padding:8px'>{_e(summary_text)}</pre>")
    p = rec.get("pack_in")
    if p:
        H.append(f"<h2>Horse or mule pack-in</h2><p><b>{_e(p['station'])}</b>"
                 + (f": <a href='{_e(p['site'])}' target='_blank' rel='noopener'>their page</a>" if p.get("site") else "")
                 + f"<br>Drop: {_e(p['drop'])}, {_e(p['drop_note'])}.<br>How far they go: {_e(p['range_note'])}"
                 f"<br>One-way: {_e(p['one_way_detail'] or p['one_way'])}<br>Prices published: {_e(p['pricing'])}<br>Season: {_e(p['season'])}</p>"
                 "<p><b>Ask when you book:</b></p><ul>" + "".join(f"<li>{_e(q)}</li>" for q in p["questions"]) + "</ul>"
                 "<p class='note'>From the station's own pages (dates in the reference file). Call or email them to book; "
                 "the planner does not contact anyone.</p>")
    sh = rec.get("shuttle")
    if sh:
        d = sh.get("drive") or {}
        drv = (f"{d['miles']:g} mi, about {d['hours']:g} h by car ({_e(d['source'])})" if "miles" in d
               else "drive time not looked up (run with --online to look it up)")
        H.append(f"<h2>Car shuttle: {_e(sh['entry'])} to {_e(sh['exit'])}</h2><p>{drv}. Straight line {sh['straight_mi']:g} mi. "
                 f"<a href='{_e(sh['link'])}' target='_blank' rel='noopener'>Driving directions</a> (online).</p>"
                 + ("<p><b>Shuttle services that may help:</b></p><ul>" + "".join(
                     f"<li><a href='{_e(x['url'])}' target='_blank' rel='noopener'>{_e(x['name'])}</a>: {_e(x['serves'])}. {_e(x.get('notes', ''))}</li>"
                     for x in sh["shuttles"]) + "</ul>" if sh["shuttles"] else
                     "<p class='note'>No hiker shuttle in the reference list serves these trailheads: plan two cars or a ride.</p>"))
    if rec.get("tracks_overlap") or rec.get("track_roles"):
        H.append("<h2>Your imported tracks</h2><table><tr><th class='l'>Track</th><th class='l'>Role</th><th>Shared with this route</th></tr>"
                 + "".join(f"<tr><td class='l'>{_e(o['name'])}</td><td class='l'>{_e(o['role'])}</td><td>{o['pct']:.0f}% ({o['miles']:.1f} mi)</td></tr>"
                           for o in rec.get("tracks_overlap", []))
                 + "</table><p class='note'>Roles: evidence = someone walked it, so the router may use one class steeper right on it; "
                   "prefer = also a bit faster; avoid = pushed away so the trip differs, unless it is the only way through.</p>")
    return "\n".join(H)


def make_overlays(adir, masks, crossings, pack, ref, P, entry_th, exit_th):
    ov = {}
    b = adir / "boundaries.geojson"
    if b.exists():
        fc = json.loads(b.read_text(encoding="utf-8"))
        col = {"Wilderness": "#2e7d32", "National Park": "#6a1b9a", "National Forest": "#795548"}
        for f in fc["features"]:
            k = f["properties"]["kind"]
            f["properties"]["style"] = dict(color=col.get(k, "#555"), weight=2 if k != "National Forest" else 1.5,
                                            fill=False, dashArray="8 4" if k == "Wilderness" else None)
        ov["Land boundaries"] = dict(data=fc, on=True)
    feats = []
    for c in crossings:
        feats.append({"type": "Feature", "properties": {"pin": "B", "color": "#455a64",
                      "text": f"Boundary, day {c['day']}, mile {c['mile']:.1f}: into {html.escape(c['to'])}"},
                      "geometry": {"type": "Point", "coordinates": [c["lon"], c["lat"]]}})
    for th, tag in ((entry_th, "Entry"), (exit_th, "Exit")):
        if th and th.get("lat") is not None:
            feats.append({"type": "Feature", "properties": {"pin": "TH", "color": "#000",
                          "text": f"{tag} trailhead: {html.escape(th['name'])}"},
                          "geometry": {"type": "Point", "coordinates": [th["lon"], th["lat"]]}})
    if feats:
        ov["Crossings and trailheads"] = dict(data={"type": "FeatureCollection", "features": feats}, on=True)
    if pack and entry_th and entry_th.get("lat") is not None:
        ov["Stock pack-in (straight line, not the trail)"] = dict(on=True, data={"type": "FeatureCollection", "features": [{
            "type": "Feature", "properties": {"style": dict(color="#8d6e63", weight=4, dashArray="2 8"),
                                              "name": f"Pack-in: {pack['station']} to {pack['drop']}"},
            "geometry": {"type": "LineString", "coordinates": [[entry_th["lon"], entry_th["lat"]], [float(P.lon[0]), float(P.lat[0])]]}}]})
    if masks.get("lines"):
        col = {"evidence": "#ff6f00", "prefer": "#00897b", "avoid": "#d81b60", "ignore": "#9e9e9e"}
        feats = []
        for name, parts in masks["lines"].items():
            role = masks["roles"].get(name, "evidence")
            for part in parts:
                feats.append({"type": "Feature", "properties": {"name": f"{name} ({role})",
                              "style": dict(color=col[role], weight=2.5, opacity=0.8, dashArray="1 5")},
                              "geometry": {"type": "LineString", "coordinates": [[b, a] for a, b in part]}})
        ov["Imported tracks"] = dict(data={"type": "FeatureCollection", "features": feats}, on=True)
    osm = adir / "osm_trails.geojson"
    if osm.exists():
        fc = json.loads(osm.read_text(encoding="utf-8"))
        for f in fc["features"]:
            f["properties"]["style"] = dict(color="#00838f", weight=1.5, dashArray="3 3")
        ov["OpenStreetMap paths"] = dict(data=fc, on=False)
    return ov


# ---------------------------------------------------------------- markdown
def write_plan_md(path, title, area, T, s, alt_rows, labels, detours, rec, days_extra):
    P = T.profile
    gm, lm = P.gain_loss(0, len(P.z) - 1)
    n = len(T.days) + rec["day_offset"]
    L = [f"# {title}", "", f"{area.get('title', '')}", "", f"Stops: {' > '.join(labels)}", "",
         f"**{P.dist[-1] / M_PER_MI:.1f} mi, +{gm * FT_PER_M:,.0f} / -{lm * FT_PER_M:,.0f} ft, {n} days, "
         f"about {P.t[-1] / 3600:.1f} h moving, {100 * (1 - P.on_trail.mean()):.0f}% off trail.**", "", rec["shape"], ""]
    if T.scale_note:
        L += [T.scale_note, ""]
    p = rec.get("pack_in")
    if p and rec["day_offset"]:
        L += [f"Day 1: pack in with {p['station']} to {p['drop']} ({p['drop_note']}). Walking starts day 2.", ""]
    dated = bool(days_extra) and any("date" in v for v in days_extra.values())
    L += ["| Day | " + ("Date | Sun | Weather | " if dated else "") + "Miles | Gain / loss ft | Moving h | Off-trail | Pack lb | Camp |",
          "|---|" + ("---|---|---|" if dated else "") + "---|---|---|---|---|---|"]
    for d in T.days:
        c = d.get("camp")
        camp = (f"{c['label']}, {c['elev_ft']:,.0f} ft, water {c['water_ft']:.0f} ft ({c['water_name']}), "
                f"{c['lat']:.5f}, {c['lon']:.5f}" + (" (your pick)" if d.get("pinned_camp") else "")) if c else "Exit"
        x = days_extra.get(d["day"], {})
        extra = ""
        if dated:
            sn = x.get("sun") or {}
            wf = x.get("weather")
            extra = (f"{x.get('date_label', '')} | {sn.get('sunrise', '')} to {sn.get('sunset', '')} | "
                     f"{', '.join(wf) if wf else ('ok' if wf == [] else 'no forecast')} | ")
        L.append(f"| {d['day']} | {extra}{d['miles']:.1f} | +{d['gain_ft']:,.0f} / -{d['loss_ft']:,.0f} | {d['hours']:.1f} | "
                 f"{d['off_trail_pct']:.0f}% | {d['pack_lb']:.0f} | {camp} |")
    if rec["land_segments"]:
        L += ["", "## Land and boundaries", ""]
        for d in T.days:
            if days_extra.get(d["day"], {}).get("land"):
                L.append(f"- Day {d['day']}: {days_extra[d['day']]['land']}")
        L += ["", "Permit details and a trip summary to paste are in permit.md."]
    L += ["", "## Lunch and water stops", ""]
    for d in T.days:
        if "lunch" in d:
            l = d["lunch"]
            L.append(f"- Day {d['day']}: mile {l['mile']:.1f}, {l['water_name']} ({l['water_ft']:.0f} ft from route)")
    L += ["", "## Passes and steep spots to verify", ""]
    for c in T.cruxes:
        L.append(f"- Mile {c['mile']:.1f}: {c['label']}, {c['elev_ft']:,.0f} ft, max map slope {c['max_slope']:.0f} deg ({c['guess']})")
    if not T.cruxes:
        L.append("- None flagged")
    L += ["", "## Perennial water near the route", ""] + [f"- Mile {w['mile']:.1f}: {w['name']}" for w in T.water]
    sh = rec.get("shuttle")
    if sh:
        d = sh.get("drive") or {}
        L += ["", f"## Car shuttle: {sh['entry']} to {sh['exit']}", "",
              (f"{d['miles']:g} mi, about {d['hours']:g} h by car." if "miles" in d else "Drive time not looked up (run with --online).")
              + f" Straight line {sh['straight_mi']:g} mi. Directions: {sh['link']}"]
        L += [f"- {x['name']}: {x['serves']} ({x['url']})" for x in sh["shuttles"]] or ["- No hiker shuttle listed for these trailheads."]
    if rec.get("tracks_overlap"):
        L += ["", "## Imported tracks on this route", ""]
        L += [f"- {o['name']} ({o['role']}): {o['pct']:.0f}% of the route, {o['miles']:.1f} mi" for o in rec["tracks_overlap"]]
    if rec["weather"]["fetched"]:
        L += ["", f"## Weather (NWS, fetched {rec['weather']['fetched']} UTC)", ""]
        for wd in rec["weather"]["days"]:
            L.append(f"- {wd['date']}: " + ((", ".join(wd["flags"]) or "nothing flagged") if wd["forecast"] else "no forecast yet"))
    if T.warnings:
        L += ["", "## Warnings", ""] + [f"- {w}" for w in T.warnings]
    if alt_rows:
        L += ["", "## Other ways through", "", "| Route | Miles | Gain ft | Moving h | Off-trail | Max slope |", "|---|---|---|---|---|---|"]
        L += [f"| {r['name']} | {r['miles']:.1f} | {r['gain_ft']:,.0f} | {r['hours']:.1f} | {r['off']:.0f}% | {r['max_slope']:.0f} deg |" for r in alt_rows]
    if detours:
        L += ["", "## Places within reach that this route skips", "",
              "Side-trip cost: moving time from the nearest point on the route out to the place and back.", ""]
        L += [f"- {d['name']} ({d['cls'].lower().replace('gap', 'pass')}): about {d['extra_h']:.1f} h out and back" for d in detours]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def write_permit_md(path, title, rec, permits, summary_text):
    L = [f"# Permit and logistics: {title}", "",
         f"Facts read from official pages on {permits['retrieved']}. Rules change: confirm on the official page before you go. "
         "This planner never reserves, pays or signs in for you.", ""]
    iss = permits.get("issuing")
    if iss:
        L += ["## Who issues the permit", "", f"**{iss['manager']}** (entry trailhead: "
              f"{(rec.get('entry_trailhead') or {}).get('name', 'not set')}).", "", iss["permit_issuer_rule"], "",
              f"- Quota: {iss.get('quota')}", f"- How to get it: {iss.get('reservation')}"]
        L += [f"- Official page: {u}" for u in iss.get("official_pages", [])]
    if rec["crossings"]:
        L += ["", "## Boundary crossings", ""]
        L += [f"- Day {c['day']}, mile {c['mile']:.1f}: {c['from_']} into {c['to']}" for c in rec["crossings"]]
    for pa in permits["areas"]:
        L += ["", f"## Rules in {pa['name']}", "", f"- Group size: {pa.get('group_size_limit')}",
              f"- Food storage: {pa.get('food_storage')}", f"- Fires: {pa.get('fire_permit')}", f"- Notes: {pa.get('notes')}"]
        L += [f"- Source: {x['url']} (read {x['read']})" for x in pa.get("sources", [])[:4]]
    p = rec.get("pack_in")
    if p:
        L += ["", "## Horse or mule pack-in", "", f"**{p['station']}** ({p['site']})", "",
              f"- Drop: {p['drop']}: {p['drop_note']}", f"- How far they go: {p['range_note']}",
              f"- One-way: {p['one_way_detail'] or p['one_way']}", f"- Published prices: {p['pricing']}", f"- Season: {p['season']}",
              "", "Ask when you book:", ""] + [f"- {q}" for q in p["questions"]]
        L += [f"- Source: {x['url']} (read {x['read']})" for x in p.get("sources", [])[:4]]
    L += ["", "## Trip summary to paste", "", "```", summary_text, "```"]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
